import os
import re
from tempfile import NamedTemporaryFile
import uuid
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

ALLOWED_RESUME_EXTENSIONS = {".pdf", ".docx"}
MAX_RESUME_FILE_SIZE = 5 * 1024 * 1024  # 5 MB

CONTENT_TYPE_BY_EXTENSION = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}

BASE_DIR = Path(__file__).resolve().parent.parent
LOCAL_UPLOAD_ROOT = BASE_DIR / "uploads"
LOCAL_APPLICATION_STORAGE_ROOT = LOCAL_UPLOAD_ROOT / "applications"
LOCAL_APPLICATION_STORAGE_ROOT.mkdir(parents=True, exist_ok=True)


def get_s3_bucket_name() -> str | None:
    if os.getenv("RESUME_STORAGE", "local") != "s3":
        return None
    bucket = os.getenv("S3_RESUME_BUCKET", "").strip()
    return bucket or None


def is_s3_enabled() -> bool:
    return get_s3_bucket_name() is not None


def _get_s3_client():
    import boto3
    from botocore.config import Config

    aws_region = os.getenv("AWS_REGION", "ap-south-2")
    aws_profile = os.getenv("AWS_PROFILE", "").strip()

    if aws_profile:
        session = boto3.Session(profile_name=aws_profile, region_name=aws_region)
    else:
        session = boto3.Session(region_name=aws_region)

    # Sign the final regional host so browsers can PUT without an S3 redirect.
    return session.client(
        "s3",
        endpoint_url=f"https://s3.{aws_region}.amazonaws.com",
        config=Config(signature_version="s3v4", s3={"addressing_style": "virtual"}),
    )


def sanitize_filename(filename: str) -> str:
    base_name = (filename or "").replace(chr(92), "/").rsplit("/", 1)[-1].strip()
    if not base_name or any(ord(char) < 32 for char in base_name):
        raise ValueError("Resume filename is required")
    stem, extension = os.path.splitext(base_name)
    return stem[:max(0, 255 - len(extension))] + extension[:255]


def validate_resume_file_metadata(filename: str, content_type: str | None = None) -> tuple[str, str, str]:
    """
    Validate extension and content type for a resume upload.
    Returns (safe_filename, extension, canonical_content_type).
    """
    safe_name = sanitize_filename(filename)
    extension = Path(safe_name).suffix.lower()

    if extension not in ALLOWED_RESUME_EXTENSIONS:
        raise ValueError("Only PDF and DOCX files are supported")

    canonical_ct = CONTENT_TYPE_BY_EXTENSION[extension]
    if content_type:
        normalized_ct = content_type.split(";", 1)[0].strip().lower()
        allowed_cts = {canonical_ct, "application/octet-stream"}
        if normalized_ct not in allowed_cts:
            raise ValueError(f"Unsupported content type: {normalized_ct}")

    return safe_name, extension, canonical_ct


def build_application_object_key(job_id: str, application_id: int, filename: str) -> str:
    safe_job_id = re.sub(r"[^A-Za-z0-9._-]", "_", job_id)
    _, extension, _ = validate_resume_file_metadata(filename)
    return f"applications/{safe_job_id}/{int(application_id)}/{uuid.uuid4().hex}{extension}"


def validate_object_key_ownership(object_key: str, job_id: str, application_id: int) -> str:
    safe_job_id = re.sub(r"[^A-Za-z0-9._-]", "_", job_id)
    expected_prefix = f"applications/{safe_job_id}/{int(application_id)}/"
    cleaned = (object_key or "").strip().lstrip("/")
    if not cleaned.startswith(expected_prefix) or ".." in cleaned:
        raise ValueError("Invalid resume object key for this application")
    extension = Path(cleaned).suffix.lower()
    if extension not in ALLOWED_RESUME_EXTENSIONS:
        raise ValueError("Invalid resume file extension in object key")
    return cleaned


def resolve_local_object_path(object_key: str) -> Path:
    cleaned = (object_key or "").strip().lstrip("/")
    if not cleaned or ".." in Path(cleaned).parts:
        raise ValueError("Invalid local storage key")

    if re.fullmatch(r"bulk/[a-f0-9]{32}\.(pdf|docx)", cleaned):
        return LOCAL_UPLOAD_ROOT / cleaned.split("/")[1]

    # Strip leading 'applications/' if present so files live cleanly under uploads/applications/
    rel_key = cleaned[len("applications/"):] if cleaned.startswith("applications/") else cleaned
    root = LOCAL_APPLICATION_STORAGE_ROOT.resolve()
    target = (root / rel_key).resolve()

    if root not in target.parents:
        raise ValueError("Path traversal detected in storage key")
    return target


def create_presigned_s3_upload_url(
    object_key: str,
    content_type: str,
    expires_in: int = 300,
) -> str:
    bucket = get_s3_bucket_name()
    if not bucket:
        raise RuntimeError("S3_RESUME_BUCKET is not configured")

    client = _get_s3_client()
    return client.generate_presigned_url(
        "put_object",
        Params={
            "Bucket": bucket,
            "Key": object_key,
            "ContentType": content_type,
        },
        ExpiresIn=expires_in,
    )


def create_presigned_s3_download_url(
    object_key: str,
    filename: str | None = None,
    expires_in: int = 300,
) -> str:
    bucket = get_s3_bucket_name()
    if not bucket:
        raise RuntimeError("S3_RESUME_BUCKET is not configured")

    params = {
        "Bucket": bucket,
        "Key": object_key,
    }
    if filename:
        safe_name = sanitize_filename(filename).replace('"', "")
        params["ResponseContentDisposition"] = f'attachment; filename="{safe_name}"'

    client = _get_s3_client()
    return client.generate_presigned_url(
        "get_object",
        Params=params,
        ExpiresIn=expires_in,
    )


def upload_bytes_to_s3(object_key: str, content: bytes, content_type: str) -> None:
    bucket = get_s3_bucket_name()
    if not bucket:
        raise RuntimeError("S3_RESUME_BUCKET is not configured")

    client = _get_s3_client()
    client.put_object(
        Bucket=bucket,
        Key=object_key,
        Body=content,
        ContentType=content_type,
    )


def save_local_object(object_key: str, content: bytes) -> Path:
    if not content:
        raise ValueError("Uploaded file is empty")
    if len(content) > MAX_RESUME_FILE_SIZE:
        raise ValueError("File exceeds 5 MB limit")

    target = resolve_local_object_path(object_key)
    target.parent.mkdir(parents=True, exist_ok=True)
    # Publish a complete file atomically and reject replays of the same key.
    with NamedTemporaryFile(dir=target.parent, delete=False) as pending:
        temporary_path = Path(pending.name)
        try:
            pending.write(content)
            pending.close()
            if os.name == "nt":
                # Windows rename fails if the destination already exists.
                temporary_path.rename(target)
            else:
                os.link(temporary_path, target)
        finally:
            pending.close()
            temporary_path.unlink(missing_ok=True)
    return target


def verify_uploaded_object(object_key: str) -> int:
    """
    Verify that the uploaded object exists and obeys non-empty / 5 MB limits.
    Returns file size in bytes.
    """
    if is_s3_enabled():
        bucket = get_s3_bucket_name()
        client = _get_s3_client()
        try:
            head = client.head_object(Bucket=bucket, Key=object_key)
        except Exception as exc:
            raise FileNotFoundError("Uploaded resume was not found in S3") from exc

        size = int(head.get("ContentLength", 0))
    else:
        target = resolve_local_object_path(object_key)
        if not target.is_file():
            raise FileNotFoundError("Uploaded resume file was not found")
        size = target.stat().st_size

    if size <= 0:
        raise ValueError("Uploaded file is empty")
    if size > MAX_RESUME_FILE_SIZE:
        raise ValueError("File exceeds 5 MB limit")
    return size


def read_object_bytes(object_key: str) -> bytes:
    if is_s3_enabled():
        bucket = get_s3_bucket_name()
        client = _get_s3_client()
        response = client.get_object(Bucket=bucket, Key=object_key)
        return response["Body"].read()

    target = resolve_local_object_path(object_key)
    if not target.is_file():
        raise FileNotFoundError("Resume file not found in local storage")
    return target.read_bytes()
