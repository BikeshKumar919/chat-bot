import logging
import os
import uuid
from decimal import Decimal
from math import isfinite
from pathlib import Path
from typing import List

from dotenv import load_dotenv
from fastapi import Body, Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi
from pydantic import BaseModel

from backend.config.database import get_db_connection
from backend.dependencies.auth import get_current_user, verify_csrf_token
from backend.repositories.resume_repository import (
    DuplicateApplicationError,
    InvalidCandidateDataError,
    create_candidate_and_application,
    get_application_by_id,
    get_dashboard_stats,
    list_applications_for_job,
    mark_application_failed,
    save_application_and_chunks,
    update_application_decision,
)
from backend.routers.auth import router as auth_router
from backend.routers.public import router as public_router
from backend.schemas.candidate_decision_schema import CandidateDecisionRequest
from backend.schemas.candidate_evaluation_request_schema import (
    CandidateEvaluationRequest,
)
from backend.schemas.job_schema import JobCreateRequest
from backend.services.batch_evaluator import evaluate_all_candidates
from backend.services.candidate_evaluator import evaluate_candidate
from backend.services.candidate_search import search_and_rank_candidates
from backend.services.job_analyzer import analyze_job_description
from backend.services.resume_information_extractor import extract_resume_information
from backend.services.resume_parser import (
    extract_resume_text,
    extract_resume_text_from_bytes,
)
from backend.services.resume_processor import process_resume
from backend.services.storage_service import (
    ALLOWED_RESUME_EXTENSIONS,
    MAX_RESUME_FILE_SIZE,
    build_application_object_key,
    create_presigned_s3_download_url,
    is_s3_enabled,
    resolve_local_object_path,
    save_local_object,
    upload_bytes_to_s3,
    validate_resume_file_metadata,
)

load_dotenv()

logger = logging.getLogger(__name__)

# --------------------------------
# 1. Initialize FastAPI
# --------------------------------

app = FastAPI(
    title="AI Resume Screening System",
    description="Upload and manage candidate resumes and applications",
    version="2.0.0",
)
app.include_router(auth_router)
app.include_router(public_router)

_default_origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:5174",
    "http://127.0.0.1:5174",
]
_extra_origins = [
    origin.strip()
    for origin in [
        os.getenv("FRONTEND_URL", ""),
        os.getenv("CANDIDATE_PORTAL_URL", ""),
        *os.getenv("CORS_ALLOW_ORIGINS", "").split(","),
    ]
    if origin.strip()
]
_allow_origins = list(dict.fromkeys([*_default_origins, *_extra_origins]))

app.add_middleware(
    CORSMiddleware,
    allow_origins=_allow_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --------------------------------
# Custom OpenAPI schema compatibility
# --------------------------------


def custom_openapi():
    if app.openapi_schema:
        return app.openapi_schema

    openapi_schema = get_openapi(
        title=app.title,
        version=app.version,
        description=app.description,
        routes=app.routes,
    )

    upload_path = openapi_schema.get("paths", {}).get("/resumes/upload", {})
    post_op = upload_path.get("post", {})
    multipart_schema = (
        post_op.get("requestBody", {})
        .get("content", {})
        .get("multipart/form-data", {})
        .get("schema")
    )

    if multipart_schema:
        if "$ref" in multipart_schema:
            schema_name = multipart_schema["$ref"].split("/")[-1]
            multipart_schema = openapi_schema["components"]["schemas"][schema_name]

        multipart_schema.setdefault("properties", {})["files"] = {
            "type": "array",
            "items": {"type": "string", "format": "binary"},
            "title": "Files",
        }

    app.openapi_schema = openapi_schema
    return app.openapi_schema


app.openapi = custom_openapi


# --------------------------------
# 2. Configure upload directory
# --------------------------------

BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_EXTENSIONS = ALLOWED_RESUME_EXTENSIONS
MAX_FILE_SIZE = MAX_RESUME_FILE_SIZE


# --------------------------------
# 3. Health API
# --------------------------------


@app.get("/health")
def health_check():
    return {
        "status": "UP",
        "message": "Resume Screening API is running",
    }


# --------------------------------
# 4. HR Bulk Resume Upload API
# --------------------------------


@app.post(
    "/resumes/upload",
    dependencies=[Depends(verify_csrf_token)],
)
def upload_resumes(
    job_id: str = Form(...),
    files: List[UploadFile] = File(...),
):
    if len(files) > 100:
        raise HTTPException(
            status_code=400,
            detail="Maximum 100 resumes can be uploaded at once",
        )

    # Verify that the job exists
    connection = get_db_connection()
    cursor = None
    try:
        cursor = connection.cursor()
        cursor.execute(
            "SELECT job_id FROM jobs WHERE job_id = %s",
            (job_id,),
        )
        job = cursor.fetchone()
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()

    if not job:
        raise HTTPException(
            status_code=404,
            detail=f"Job not found: {job_id}",
        )

    results = []

    for file in files:
        application_id = None
        candidate_id = None

        try:
            safe_filename, extension, canonical_ct = validate_resume_file_metadata(
                file.filename or "",
                file.content_type,
            )
            content = file.file.read(MAX_FILE_SIZE + 1)

            if not content:
                raise ValueError("Uploaded file is empty")

            if len(content) > MAX_FILE_SIZE:
                raise ValueError("File exceeds 5 MB limit")

            # Extract text directly from uploaded bytes
            resume_text = extract_resume_text_from_bytes(content, safe_filename)
            if not resume_text.strip():
                raise ValueError("No readable text found in resume")

            # Extract structured information ONCE before creating candidate/application
            resume_information = extract_resume_information(resume_text)
            resume_info_dict = resume_information.model_dump()

            # Create candidate (or reuse existing via normalized_email) and application
            created = create_candidate_and_application(
                job_id=job_id,
                resume_filename=safe_filename,
                resume_information=resume_info_dict,
                processing_status="PROCESSING",
                allow_email_name_fallback=True,
            )
            application_id = created["application_id"]
            candidate_id = created["candidate_id"]

            # Store resume file in S3 when configured, else locally
            if is_s3_enabled():
                object_key = build_application_object_key(
                    job_id=job_id,
                    application_id=application_id,
                    filename=safe_filename,
                )
                upload_bytes_to_s3(object_key, content, canonical_ct)
            else:
                object_key = f"bulk/{uuid.uuid4().hex}{extension}"
                save_local_object(object_key, content)

            # Chunk and embed without invoking the LLM a second time
            processed = process_resume(
                resume_text=resume_text,
                application_id=application_id,
                resume_information=resume_information,
            )

            saved = save_application_and_chunks(
                application_id=application_id,
                resume_information=processed["resume_information"],
                chunks=processed["chunks"],
                object_key=object_key,
            )

            results.append({
                "application_id": application_id,
                "candidate_id": candidate_id,
                "filename": file.filename,
                "status": "success",
                "chunks_saved": saved["chunks_saved"],
            })

        except DuplicateApplicationError as error:
            results.append({
                "application_id": None,
                "candidate_id": error.candidate_id,
                "filename": file.filename,
                "status": "failed",
                "message": str(error),
            })

        except InvalidCandidateDataError as error:
            results.append({
                "application_id": None,
                "candidate_id": None,
                "filename": file.filename,
                "status": "failed",
                "message": str(error),
            })

        except ValueError as error:
            logger.warning("Bulk upload validation failed for file %s: %s", file.filename, error)
            if application_id is not None:
                try:
                    mark_application_failed(application_id)
                except Exception:
                    logger.exception(
                        "Failed to mark application %s as FAILED",
                        application_id,
                    )

            results.append({
                "application_id": application_id,
                "candidate_id": candidate_id,
                "filename": file.filename,
                "status": "failed",
                "message": str(error),
            })

        except Exception:
            logger.exception("Bulk upload failed for file %s", file.filename)
            if application_id is not None:
                try:
                    mark_application_failed(application_id)
                except Exception:
                    logger.exception(
                        "Failed to mark application %s as FAILED",
                        application_id,
                    )

            results.append({
                "application_id": application_id,
                "candidate_id": candidate_id,
                "filename": file.filename,
                "status": "failed",
                "message": "Resume processing failed.",
            })

        finally:
            file.file.close()

    successful = sum(1 for item in results if item["status"] == "success")

    return {
        "job_id": job_id,
        "total_processed": len(results),
        "successful": successful,
        "failed": len(results) - successful,
        "candidates": results,
    }


@app.post(
    "/resumes/extract",
    dependencies=[Depends(verify_csrf_token)],
)
async def extract_resumes():
    results = []

    for file_path in UPLOAD_DIR.iterdir():
        if not file_path.is_file() or file_path.suffix.lower() not in ALLOWED_EXTENSIONS:
            continue

        try:
            extracted_text = extract_resume_text(file_path)

            if not extracted_text:
                results.append({
                    "candidate_id": file_path.stem,
                    "filename": file_path.name,
                    "status": "failed",
                    "message": "No text found in resume",
                })
                continue

            results.append({
                "candidate_id": file_path.stem,
                "filename": file_path.name,
                "status": "success",
                "character_count": len(extracted_text),
                "extracted_text": extracted_text,
            })

        except Exception as error:
            results.append({
                "candidate_id": file_path.stem,
                "filename": file_path.name,
                "status": "failed",
                "message": str(error),
            })

    return {
        "total_processed": len(results),
        "successful": sum(1 for result in results if result["status"] == "success"),
        "failed": sum(1 for result in results if result["status"] == "failed"),
        "candidates": results,
    }


class JobDescriptionRequest(BaseModel):
    job_description: str


@app.post(
    "/jobs/analyze",
    dependencies=[Depends(verify_csrf_token)],
)
async def analyze_job(request: JobDescriptionRequest):
    try:
        result = analyze_job_description(request.job_description)
        return {
            "message": "Job description analyzed successfully",
            "job": result,
        }
    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )


@app.post(
    "/candidates/evaluate",
    dependencies=[Depends(verify_csrf_token)],
)
async def evaluate_candidates(request: JobDescriptionRequest):
    try:
        job = analyze_job_description(request.job_description)
        result = evaluate_all_candidates(
            upload_dir=UPLOAD_DIR,
            job=job,
        )
        return {
            "message": "Candidate evaluation completed",
            "job": job,
            "evaluation": result,
        }
    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )


def _replace_non_finite_numbers(value):
    """Use JSON null for non-finite numbers, including in stored resume metadata."""
    if isinstance(value, float):
        return value if isfinite(value) else None
    if isinstance(value, Decimal):
        return value if value.is_finite() else None
    if isinstance(value, dict):
        return {key: _replace_non_finite_numbers(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_replace_non_finite_numbers(item) for item in value]
    return value


class CandidateSearchRequest(BaseModel):
    job_id: str


@app.post(
    "/candidates/search",
    dependencies=[Depends(verify_csrf_token)],
)
def search_candidates(request: CandidateSearchRequest):
    try:
        return _replace_non_finite_numbers(search_and_rank_candidates(job_id=request.job_id))
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error))


@app.get(
    "/jobs",
    dependencies=[Depends(get_current_user)],
)
def get_all_jobs():
    connection = get_db_connection()
    cursor = None

    try:
        cursor = connection.cursor()
        sql = """
            SELECT
                job_id,
                title,
                description,
                required_skills,
                preferred_skills,
                minimum_experience,
                created_at
            FROM jobs
            ORDER BY created_at DESC;
        """
        cursor.execute(sql)
        rows = cursor.fetchall()

        jobs = [
            {
                "job_id": row[0],
                "title": row[1],
                "description": row[2],
                "required_skills": row[3] or [],
                "preferred_skills": row[4] or [],
                "minimum_experience": (
                    float(row[5]) if row[5] is not None else None
                ),
                "created_at": row[6],
            }
            for row in rows
        ]

        return {
            "total_jobs": len(jobs),
            "jobs": jobs,
        }

    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


@app.get(
    "/jobs/{job_id}/applications",
    dependencies=[Depends(get_current_user)],
)
def get_job_applications(job_id: str):
    applications = list_applications_for_job(job_id)
    return {
        "job_id": job_id,
        "total_applications": len(applications),
        "applications": applications,
    }


@app.get(
    "/dashboard/stats",
    dependencies=[Depends(get_current_user)],
)
def dashboard_stats():
    return get_dashboard_stats()


@app.get(
    "/applications/{application_id}",
    dependencies=[Depends(get_current_user)],
)
def get_application(application_id: int):
    application = get_application_by_id(application_id)

    if application is None:
        raise HTTPException(
            status_code=404,
            detail="Application not found",
        )

    return _replace_non_finite_numbers(application)


@app.get(
    "/applications/{application_id}/resume-url",
    dependencies=[Depends(get_current_user)],
)
def get_application_resume_download_url(application_id: int, request: Request):
    application = get_application_by_id(application_id)
    if application is None:
        raise HTTPException(status_code=404, detail="Application not found")

    object_key = application.get("s3_key")
    if not object_key:
        raise HTTPException(status_code=404, detail="Resume file is unavailable")

    if is_s3_enabled() and not object_key.startswith("bulk/"):
        url = create_presigned_s3_download_url(
            object_key=object_key, filename=application.get("resume_filename"), expires_in=300
        )
        return {"application_id": application_id, "download_url": url, "expires_in": 300}

    local_resume_path(application)
    return {
        "application_id": application_id,
        "download_url": str(request.url_for("download_application_resume", application_id=application_id)),
    }


def local_resume_path(application: dict) -> Path:
    try:
        path = resolve_local_object_path(application.get("s3_key") or "")
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Resume file is unavailable") from exc
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Resume file is unavailable")
    return path


@app.get(
    "/applications/{application_id}/resume",
    dependencies=[Depends(get_current_user)],
)
def download_application_resume(application_id: int):
    application = get_application_by_id(application_id)
    if application is None:
        raise HTTPException(status_code=404, detail="Application not found")
    return FileResponse(
        local_resume_path(application),
        filename=application.get("resume_filename") or "resume",
        headers={"Cache-Control": "no-store"},
    )


@app.post(
    "/jobs",
    dependencies=[Depends(verify_csrf_token)],
    status_code=201,
)
def create_job(request: JobCreateRequest):
    connection = get_db_connection()
    cursor = None

    try:
        cursor = connection.cursor()
        job_id = f"JOB-{uuid.uuid4().hex[:8].upper()}"

        sql = """
            INSERT INTO jobs (
                job_id,
                title,
                description,
                required_skills,
                preferred_skills,
                minimum_experience
            )
            VALUES (%s, %s, %s, %s, %s, %s)
            RETURNING
                job_id,
                title,
                description,
                required_skills,
                preferred_skills,
                minimum_experience,
                created_at;
        """

        cursor.execute(
            sql,
            (
                job_id,
                request.title,
                request.description,
                request.required_skills,
                request.preferred_skills,
                request.minimum_experience,
            ),
        )

        row = cursor.fetchone()
        connection.commit()

        return {
            "message": "Job created successfully",
            "job": {
                "job_id": row[0],
                "title": row[1],
                "description": row[2],
                "required_skills": row[3] or [],
                "preferred_skills": row[4] or [],
                "minimum_experience": (
                    float(row[5]) if row[5] is not None else None
                ),
                "created_at": row[6],
            },
        }

    except Exception:
        connection.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to create job",
        )

    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


@app.put(
    "/applications/{application_id}/decision",
    dependencies=[Depends(verify_csrf_token)],
)
def update_application_review(
    application_id: int,
    request: CandidateDecisionRequest,
):
    try:
        result = update_application_decision(
            application_id=application_id,
            review_status=request.review_status,
            recruiter_notes=request.recruiter_notes,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))

    if result is None:
        raise HTTPException(
            status_code=404,
            detail="Application not found",
        )

    return {
        "message": "Application decision updated successfully",
        "application_id": result["application_id"],
        "review_status": result["review_status"],
        "recruiter_notes": result["recruiter_notes"],
        "reviewed_at": result["reviewed_at"],
    }


@app.post(
    "/applications/{application_id}/evaluate",
    dependencies=[Depends(verify_csrf_token)],
)
def evaluate_application_api(
    application_id: int,
    request: CandidateEvaluationRequest | None = Body(default=None),
):
    try:
        return evaluate_candidate(application_id=application_id)

    except ValueError as e:
        raise HTTPException(
            status_code=400,
            detail=str(e),
        )

    except Exception:
        logger.exception("Application evaluation failed for %s", application_id)
        raise HTTPException(
            status_code=502,
            detail="Candidate evaluation service is temporarily unavailable.",
        )