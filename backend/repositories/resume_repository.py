
import re
from math import isfinite

from pgvector.psycopg2 import register_vector
from psycopg2 import errors as pg_errors
from psycopg2.extras import Json

from backend.config.database import get_db_connection

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
ALLOWED_PROCESSING_STATUSES = {
    "PENDING_UPLOAD",
    "UPLOADED",
    "PROCESSING",
    "COMPLETED",
    "FAILED",
}
ALLOWED_REVIEW_STATUSES = {
    "PENDING",
    "SHORTLISTED",
    "REJECTED",
    "ON_HOLD",
}
EXPECTED_EMBEDDING_DIMENSIONS = 384


class DuplicateApplicationError(Exception):
    """Raised when a candidate already has an application for the same job."""

    def __init__(self, message: str, candidate_id: int | None = None, job_id: str | None = None):
        super().__init__(message)
        self.candidate_id = candidate_id
        self.job_id = job_id


class InvalidCandidateDataError(ValueError):
    """Raised when required candidate identity data is missing or invalid."""


def read_experience(value) -> float | None:
    """Treat non-finite values in existing database rows as missing experience."""
    if value is None:
        return None
    years = float(value)
    return years if isfinite(years) else None


def _validate_email(email: str | None) -> str:
    cleaned = (email or "").strip()
    if not cleaned or len(cleaned) > 255 or not EMAIL_REGEX.match(cleaned):
        raise InvalidCandidateDataError("A valid candidate email is required")
    return cleaned


def _resolve_candidate_name(
    raw_name: str | None,
    email: str,
    allow_email_name_fallback: bool
) -> str:
    cleaned = (raw_name or "").strip()
    if cleaned:
        if len(cleaned) > 255:
            cleaned = cleaned[:255].strip()
        return cleaned

    if allow_email_name_fallback:
        local_part = email.split("@", 1)[0].strip()
        if local_part and any(ch.isalnum() for ch in local_part):
            return local_part[:255]

    raise InvalidCandidateDataError(
        "Candidate name is missing and could not be determined from email"
    )


def _clean_optional_phone(phone: str | None) -> str | None:
    cleaned = (phone or "").strip()
    if not cleaned:
        return None
    return cleaned[:50]


def create_candidate_and_application(
    job_id: str,
    resume_filename: str | None,
    resume_information: dict,
    processing_status: str = "PENDING_UPLOAD",
    s3_key: str | None = None,
    uploaded_at_now: bool = False,
    allow_email_name_fallback: bool = False,
):
    """
    Find or create a candidate using their normalized email address
    (preserving existing non-empty profile fields), then create a
    separate application for the requested job.
    """
    if processing_status not in ALLOWED_PROCESSING_STATUSES:
        raise ValueError(f"Invalid processing status: {processing_status}")

    email = _validate_email(resume_information.get("email"))
    candidate_name = _resolve_candidate_name(
        resume_information.get("candidate_name"),
        email=email,
        allow_email_name_fallback=allow_email_name_fallback,
    )
    phone = _clean_optional_phone(resume_information.get("phone"))

    connection = get_db_connection()
    cursor = None

    try:
        cursor = connection.cursor()

        # Verify job exists before inserting candidate/application.
        cursor.execute("SELECT 1 FROM jobs WHERE job_id = %s", (job_id,))
        if cursor.fetchone() is None:
            raise ValueError(f"Job not found: {job_id}")

        # 1. Find an existing candidate or create a new candidate without
        # overwriting existing non-empty name or phone values.
        candidate_query = """
            INSERT INTO candidates (
                candidate_name,
                email,
                phone
            )
            VALUES (%s, %s, %s)
            ON CONFLICT (normalized_email)
            DO UPDATE SET
                candidate_name = CASE
                    WHEN NULLIF(TRIM(candidates.candidate_name), '') IS NULL
                     AND NULLIF(TRIM(EXCLUDED.candidate_name), '') IS NOT NULL
                    THEN TRIM(EXCLUDED.candidate_name)
                    ELSE candidates.candidate_name
                END,
                phone = CASE
                    WHEN NULLIF(TRIM(candidates.phone), '') IS NULL
                     AND NULLIF(TRIM(EXCLUDED.phone), '') IS NOT NULL
                    THEN TRIM(EXCLUDED.phone)
                    ELSE candidates.phone
                END,
                updated_at = CURRENT_TIMESTAMP
            RETURNING candidate_id
        """

        cursor.execute(
            candidate_query,
            (candidate_name, email, phone),
        )
        candidate_id = cursor.fetchone()[0]

        # 2. Create a separate application for this job.
        application_query = """
            INSERT INTO applications (
                candidate_id,
                job_id,
                resume_filename,
                s3_key,
                processing_status,
                uploaded_at
            )
            VALUES (
                %s,
                %s,
                %s,
                %s,
                %s,
                CASE WHEN %s THEN CURRENT_TIMESTAMP ELSE NULL END
            )
            RETURNING application_id
        """

        try:
            cursor.execute(
                application_query,
                (
                    candidate_id,
                    job_id,
                    resume_filename,
                    s3_key,
                    processing_status,
                    uploaded_at_now,
                ),
            )
        except pg_errors.UniqueViolation as exc:
            connection.rollback()
            raise DuplicateApplicationError(
                f"Candidate has already applied for job {job_id}",
                candidate_id=candidate_id,
                job_id=job_id,
            ) from exc

        application_id = cursor.fetchone()[0]
        connection.commit()

        return {
            "candidate_id": candidate_id,
            "application_id": application_id,
            "processing_status": processing_status,
            "profile_saved": True,
            "application_created": True,
        }

    except Exception:
        connection.rollback()
        raise

    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


def mark_application_uploaded(
    application_id: int,
    resume_filename: str,
    s3_key: str,
    *,
    start_processing: bool = False,
) -> dict | None:
    """
    Record an upload and optionally claim processing in the same transaction.
    Returns None if the application does not exist or is not in an uploadable state.
    """
    connection = get_db_connection()
    cursor = None

    try:
        cursor = connection.cursor()
        cursor.execute(
            """
            UPDATE applications
            SET
                resume_filename = %s,
                s3_key = %s,
                processing_status = %s,
                uploaded_at = CURRENT_TIMESTAMP
            WHERE application_id = %s
              AND processing_status IN ('PENDING_UPLOAD', 'FAILED')
            RETURNING application_id, job_id, resume_filename, s3_key, processing_status, uploaded_at
            """,
            (resume_filename, s3_key, 'PROCESSING' if start_processing else 'UPLOADED', application_id),
        )
        row = cursor.fetchone()
        if row is None:
            connection.rollback()
            return None

        connection.commit()
        return {
            "application_id": row[0],
            "job_id": row[1],
            "resume_filename": row[2],
            "s3_key": row[3],
            "processing_status": row[4],
            "uploaded_at": row[5],
        }
    except Exception:
        connection.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


def mark_application_processing(application_id: int) -> bool:
    """
    Transition an UPLOADED or FAILED application to PROCESSING.
    """
    connection = get_db_connection()
    cursor = None

    try:
        cursor = connection.cursor()
        cursor.execute(
            """
            UPDATE applications
            SET processing_status = 'PROCESSING'
            WHERE application_id = %s
              AND processing_status IN ('UPLOADED', 'FAILED')
            """,
            (application_id,),
        )
        updated = cursor.rowcount == 1
        connection.commit()
        return updated
    except Exception:
        connection.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


def mark_application_failed(application_id: int) -> None:
    """
    Mark an application as FAILED so it never remains stuck in PROCESSING.
    """
    connection = get_db_connection()
    cursor = None

    try:
        cursor = connection.cursor()
        cursor.execute(
            """
            UPDATE applications
            SET processing_status = 'FAILED'
            WHERE application_id = %s
            """,
            (application_id,),
        )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


def save_application_and_chunks(
    application_id: int,
    resume_information: dict,
    chunks: list,
    *,
    object_key: str | None = None,
):
    """
    Save extracted resume information and 384-dim vector chunks
    against a specific application, then mark it COMPLETED.
    """
    if not chunks:
        raise ValueError("Cannot complete processing without resume chunks")

    seen_indices = set()
    for chunk in chunks:
        if (
            "application_id" in chunk
            and int(chunk["application_id"]) != int(application_id)
        ):
            raise ValueError("Application ID mismatch in resume chunk")
        idx = int(chunk["chunk_index"])
        if idx in seen_indices:
            raise ValueError(f"Duplicate chunk_index {idx} for application {application_id}")
        seen_indices.add(idx)

        embedding = chunk.get("embedding")
        if embedding is None or len(embedding) != EXPECTED_EMBEDDING_DIMENSIONS:
            raise ValueError(
                f"Expected {EXPECTED_EMBEDDING_DIMENSIONS}-dimensional embedding"
            )

    connection = get_db_connection()
    cursor = None

    try:
        register_vector(connection)
        cursor = connection.cursor()

        # 1. Update application-specific resume information.
        application_query = """
            UPDATE applications
            SET
                extracted_experience = %s,
                extracted_skills = %s,
                education = %s,
                projects = %s,
                s3_key = COALESCE(%s, s3_key),
                uploaded_at = COALESCE(uploaded_at, CURRENT_TIMESTAMP)
            WHERE application_id = %s
        """

        cursor.execute(
            application_query,
            (
                resume_information.get("total_experience_years"),
                resume_information.get("skills") or [],
                Json(resume_information.get("education") or []),
                Json(resume_information.get("projects") or []),
                object_key,
                application_id,
            ),
        )

        if cursor.rowcount != 1:
            raise ValueError(
                f"Application {application_id} does not exist"
            )

        # 2. Remove previous chunks for this application.
        cursor.execute(
            """
            DELETE FROM resume_chunks
            WHERE application_id = %s
            """,
            (application_id,),
        )

        # 3. Insert the new chunks and their embeddings.
        chunk_query = """
            INSERT INTO resume_chunks (
                application_id,
                chunk_index,
                chunk_text,
                embedding
            )
            VALUES (%s, %s, %s, %s)
        """

        for chunk in chunks:
            cursor.execute(
                chunk_query,
                (
                    application_id,
                    chunk["chunk_index"],
                    chunk["chunk_text"],
                    chunk["embedding"],
                ),
            )

        # 4. Mark processing as completed only after all chunks are saved.
        cursor.execute(
            """
            UPDATE applications
            SET processing_status = 'COMPLETED'
            WHERE application_id = %s
            """,
            (application_id,),
        )

        connection.commit()

        return {
            "application_id": application_id,
            "profile_updated": True,
            "chunks_saved": len(chunks),
            "processing_status": "COMPLETED",
        }

    except Exception:
        connection.rollback()
        raise

    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


def get_application_upload_state(application_id: int) -> dict | None:
    """
    Retrieve minimal internal upload state for an application
    (never exposed directly on public GET endpoints).
    """
    connection = get_db_connection()
    cursor = None

    try:
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT
                application_id,
                job_id,
                processing_status,
                s3_key,
                resume_filename
            FROM applications
            WHERE application_id = %s
            """,
            (application_id,),
        )
        row = cursor.fetchone()
        if row is None:
            return None

        return {
            "application_id": row[0],
            "job_id": row[1],
            "processing_status": row[2],
            "s3_key": row[3],
            "resume_filename": row[4],
        }
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


def get_application_by_id(application_id: int):
    """
    Retrieve an application together with its candidate and job information.
    """
    connection = get_db_connection()
    cursor = None

    try:
        cursor = connection.cursor()

        sql = """
            SELECT
                a.application_id,
                a.candidate_id,
                a.job_id,
                a.resume_filename,
                a.s3_key,
                c.candidate_name,
                c.email,
                c.phone,
                a.extracted_experience,
                a.extracted_skills,
                a.education,
                a.projects,
                a.processing_status,
                a.review_status,
                a.recruiter_notes,
                a.applied_at,
                a.uploaded_at,
                a.reviewed_at,
                j.title,
                j.description,
                j.required_skills,
                j.preferred_skills,
                j.minimum_experience
            FROM applications a
            JOIN candidates c
                ON a.candidate_id = c.candidate_id
            JOIN jobs j
                ON a.job_id = j.job_id
            WHERE a.application_id = %s
        """

        cursor.execute(sql, (application_id,))
        row = cursor.fetchone()

        if row is None:
            return None

        return {
            "application_id": row[0],
            "candidate_id": row[1],
            "job_id": row[2],
            "resume_filename": row[3],
            "s3_key": row[4],
            "candidate_name": row[5],
            "email": row[6],
            "phone": row[7],
            "experience_years": read_experience(row[8]),
            "skills": row[9] or [],
            "education": row[10] or [],
            "projects": row[11] or [],
            "processing_status": row[12],
            "review_status": row[13],
            "recruiter_notes": row[14],
            "applied_at": row[15],
            "uploaded_at": row[16],
            "reviewed_at": row[17],
            "job_title": row[18],
            "job_description": row[19],
            "job_required_skills": row[20] or [],
            "job_preferred_skills": row[21] or [],
            "job_minimum_experience": read_experience(row[22]),
        }

    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


def update_application_decision(
    application_id: int,
    review_status: str,
    recruiter_notes: str | None,
):
    """
    Update the HR review decision for a specific application.
    """
    if review_status not in ALLOWED_REVIEW_STATUSES:
        raise ValueError(f"Invalid review status: {review_status}")

    connection = get_db_connection()
    cursor = None

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            UPDATE applications
            SET
                review_status = %s,
                recruiter_notes = %s,
                reviewed_at = CURRENT_TIMESTAMP
            WHERE application_id = %s
            RETURNING
                application_id,
                review_status,
                recruiter_notes,
                reviewed_at
            """,
            (
                review_status,
                recruiter_notes,
                application_id,
            ),
        )

        result = cursor.fetchone()

        if result is None:
            connection.rollback()
            return None

        connection.commit()

        return {
            "application_id": result[0],
            "review_status": result[1],
            "recruiter_notes": result[2],
            "reviewed_at": result[3],
        }

    except Exception:
        connection.rollback()
        raise

    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


def get_dashboard_stats() -> dict:
    """
    Return recruiter dashboard summary counts using the migrated schema.
    """
    connection = get_db_connection()
    cursor = None

    try:
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT
                (SELECT COUNT(*) FROM jobs) AS total_jobs,
                (SELECT COUNT(*) FROM candidates) AS total_candidates,
                (SELECT COUNT(*) FROM applications) AS total_applications,
                (
                    SELECT COUNT(*)
                    FROM applications
                    WHERE uploaded_at IS NOT NULL
                ) AS total_resumes,
                (
                    SELECT COUNT(*)
                    FROM applications
                    WHERE uploaded_at >= CURRENT_TIMESTAMP - INTERVAL '7 days'
                ) AS recent_uploads;
            """
        )
        row = cursor.fetchone()
        return {
            "total_jobs": row[0],
            "total_candidates": row[1],
            "total_applications": row[2],
            "total_resumes": row[3],
            "recent_uploads": row[4],
        }
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


def list_public_jobs() -> list[dict]:
    """
    List public job openings without any candidate or internal HR metadata.
    """
    connection = get_db_connection()
    cursor = None

    try:
        cursor = connection.cursor()
        cursor.execute(
            """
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
        )
        rows = cursor.fetchall()
        return [
            {
                "job_id": row[0],
                "title": row[1],
                "description": row[2],
                "required_skills": row[3] or [],
                "preferred_skills": row[4] or [],
                "minimum_experience": read_experience(row[5]),
                "created_at": row[6],
            }
            for row in rows
        ]
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


def get_public_job_by_id(job_id: str) -> dict | None:
    """
    Retrieve public details for a single job opening.
    """
    connection = get_db_connection()
    cursor = None

    try:
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT
                job_id,
                title,
                description,
                required_skills,
                preferred_skills,
                minimum_experience,
                created_at
            FROM jobs
            WHERE job_id = %s;
            """,
            (job_id,),
        )
        row = cursor.fetchone()
        if row is None:
            return None
        return {
            "job_id": row[0],
            "title": row[1],
            "description": row[2],
            "required_skills": row[3] or [],
            "preferred_skills": row[4] or [],
            "minimum_experience": read_experience(row[5]),
            "created_at": row[6],
        }
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


def list_applications_for_job(job_id: str) -> list[dict]:
    """
    Retrieve all applications for a given job (for authenticated HR use).
    """
    connection = get_db_connection()
    cursor = None

    try:
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT
                a.application_id,
                a.candidate_id,
                a.job_id,
                c.candidate_name,
                c.email,
                c.phone,
                a.resume_filename,
                a.extracted_experience,
                a.extracted_skills,
                a.processing_status,
                a.review_status,
                a.applied_at,
                a.uploaded_at,
                a.reviewed_at
            FROM applications a
            JOIN candidates c
                ON a.candidate_id = c.candidate_id
            WHERE a.job_id = %s
            ORDER BY a.applied_at DESC;
            """,
            (job_id,),
        )
        rows = cursor.fetchall()
        return [
            {
                "application_id": row[0],
                "candidate_id": row[1],
                "job_id": row[2],
                "candidate_name": row[3],
                "email": row[4],
                "phone": row[5],
                "resume_filename": row[6],
                "experience_years": read_experience(row[7]),
                "skills": row[8] or [],
                "processing_status": row[9],
                "review_status": row[10],
                "applied_at": row[11],
                "uploaded_at": row[12],
                "reviewed_at": row[13],
            }
            for row in rows
        ]
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()
