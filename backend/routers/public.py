import logging
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query, Request, status

from backend.repositories.resume_repository import (
    DuplicateApplicationError,
    InvalidCandidateDataError,
    create_candidate_and_application,
    get_application_upload_state,
    get_public_job_by_id,
    list_public_jobs,
    mark_application_failed,
    mark_application_uploaded,
    save_application_and_chunks,
)
from backend.schemas.application_schema import (
    PublicApplicationCreateRequest,
    PublicConfirmUploadRequest,
    PublicUploadUrlRequest,
)
from backend.services.resume_information_extractor import extract_resume_information
from backend.services.resume_parser import extract_resume_text_from_bytes
from backend.services.resume_processor import process_resume
from backend.services.storage_service import (
    MAX_RESUME_FILE_SIZE,
    build_application_object_key,
    create_presigned_s3_upload_url,
    is_s3_enabled,
    read_object_bytes,
    save_local_object,
    validate_object_key_ownership,
    validate_resume_file_metadata,
    verify_uploaded_object,
)
from backend.services.upload_token import (
    generate_application_upload_token,
    generate_local_put_token,
    verify_application_upload_token,
    verify_local_put_token,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/public", tags=["Public Candidate Portal"])


@router.get("/jobs")
def get_public_jobs():
    jobs = list_public_jobs()
    return {
        "total_jobs": len(jobs),
        "jobs": jobs,
    }


@router.get("/jobs/{job_id}")
def get_public_job(job_id: str):
    job = get_public_job_by_id(job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found",
        )
    return job


@router.post("/applications", status_code=status.HTTP_201_CREATED)
def create_public_application(request: PublicApplicationCreateRequest):
    try:
        created = create_candidate_and_application(
            job_id=request.job_id.strip(),
            resume_filename=None,
            resume_information={
                "candidate_name": request.candidate_name,
                "email": request.email,
                "phone": request.phone,
            },
            processing_status="PENDING_UPLOAD",
            allow_email_name_fallback=False,
        )
    except DuplicateApplicationError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An application with this email already exists for this job.",
        ) from exc
    except InvalidCandidateDataError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    application_id = created["application_id"]
    upload_token, expires_at = generate_application_upload_token(application_id)

    return {
        "application_id": application_id,
        "job_id": request.job_id.strip(),
        "processing_status": created["processing_status"],
        "upload_token": upload_token,
        "upload_token_expires_at": expires_at.isoformat(),
    }


@router.post("/applications/{application_id}/upload-url")
def request_public_upload_url(
    application_id: int,
    payload: PublicUploadUrlRequest,
    http_request: Request,
):
    try:
        verify_application_upload_token(payload.upload_token, application_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc

    state = get_application_upload_state(application_id)
    if state is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Application not found",
        )

    if state["processing_status"] not in ("PENDING_UPLOAD", "FAILED"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Resume upload is not allowed for the current application state.",
        )

    try:
        safe_filename, _, canonical_content_type = validate_resume_file_metadata(
            payload.filename,
            payload.content_type,
        )
        object_key = build_application_object_key(
            job_id=state["job_id"],
            application_id=application_id,
            filename=safe_filename,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    upload_ticket, _ = generate_local_put_token(
        application_id=application_id,
        object_key=object_key,
        filename=safe_filename,
        content_type=canonical_content_type,
    )
    if is_s3_enabled():
        upload_url = create_presigned_s3_upload_url(
            object_key=object_key,
            content_type=canonical_content_type,
            expires_in=300,
        )
        storage_mode = "s3"
    else:
        base_url = str(http_request.base_url).rstrip("/")
        upload_url = (
            f"{base_url}/public/applications/{application_id}/local-upload"
            f"?token={upload_ticket}"
        )
        storage_mode = "local"

    return {
        "application_id": application_id,
        "storage_mode": storage_mode,
        "upload_url": upload_url,
        "upload_ticket": upload_ticket,
        "object_key": object_key,
        "content_type": canonical_content_type,
        "max_file_size": MAX_RESUME_FILE_SIZE,
    }


@router.put("/applications/{application_id}/local-upload")
async def upload_resume_to_local_fallback(
    application_id: int,
    http_request: Request,
    token: str = Query(..., min_length=10),
):
    if is_s3_enabled():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Local upload fallback is disabled when S3 storage is enabled.",
        )

    try:
        token_payload = verify_local_put_token(token, application_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc

    state = get_application_upload_state(application_id)
    if state is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Application not found",
        )

    if state["processing_status"] not in ("PENDING_UPLOAD", "FAILED"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Resume upload is not allowed for the current application state.",
        )

    expected_ct = token_payload.get("content_type")
    request_ct = (http_request.headers.get("content-type") or "").split(";", 1)[0].strip().lower()
    if request_ct and request_ct not in (expected_ct, "application/octet-stream"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported Content-Type: {request_ct}",
        )

    content = bytearray()
    async for chunk in http_request.stream():
        if len(content) + len(chunk) > MAX_RESUME_FILE_SIZE:
            raise HTTPException(status_code=413, detail="File exceeds 5 MB limit")
        content.extend(chunk)
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty",
        )

    try:
        object_key = validate_object_key_ownership(
            token_payload.get("object_key", ""),
            job_id=state["job_id"],
            application_id=application_id,
        )
        save_local_object(object_key, content)
    except FileExistsError as exc:
        raise HTTPException(status_code=409, detail="This upload URL has already been used.") from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    return {
        "application_id": application_id,
        "object_key": object_key,
        "size_bytes": len(content),
        "status": "uploaded",
    }


@router.post("/applications/{application_id}/confirm-upload")
def confirm_public_upload(
    application_id: int,
    payload: PublicConfirmUploadRequest,
):
    try:
        verify_application_upload_token(payload.upload_token, application_id)
        ticket = verify_local_put_token(payload.upload_ticket, application_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc

    state = get_application_upload_state(application_id)
    if state is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Application not found",
        )

    if state["processing_status"] not in ("PENDING_UPLOAD", "FAILED"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This application's resume upload has already been confirmed.",
        )

    try:
        safe_filename, extension, _ = validate_resume_file_metadata(payload.filename)
        object_key = validate_object_key_ownership(
            payload.object_key,
            job_id=state["job_id"],
            application_id=application_id,
        )
        if (object_key, safe_filename) != (ticket["object_key"], ticket["filename"]):
            raise ValueError("Resume key or filename does not match the issued upload URL")
        if Path(object_key).suffix.lower() != extension:
            raise ValueError("Uploaded object extension does not match filename")
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    try:
        verify_uploaded_object(object_key)
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded resume could not be verified. Please upload the file first.",
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    updated = mark_application_uploaded(
        application_id=application_id,
        resume_filename=safe_filename,
        s3_key=object_key,
        start_processing=True,
    )
    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This application's resume upload has already been confirmed.",
        )

    try:
        file_bytes = read_object_bytes(object_key)
        resume_text = extract_resume_text_from_bytes(file_bytes, safe_filename)
        if not resume_text.strip():
            raise ValueError("No readable text found in resume")

        # Extract structured information once
        resume_information = extract_resume_information(resume_text)

        processed = process_resume(
            resume_text=resume_text,
            application_id=application_id,
            resume_information=resume_information,
        )

        saved = save_application_and_chunks(
            application_id=application_id,
            resume_information=processed["resume_information"],
            chunks=processed["chunks"],
        )

        return {
            "application_id": application_id,
            "job_id": state["job_id"],
            "processing_status": saved["processing_status"],
            "message": "Application submitted and resume processed successfully.",
        }

    except ValueError as exc:
        logger.warning(
            "Validation error while processing public application %s: %s",
            application_id,
            exc,
        )
        mark_application_failed(application_id)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        logger.exception(
            "Unexpected error processing public application %s",
            application_id,
        )
        mark_application_failed(application_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to process uploaded resume. Please try again.",
        ) from exc
