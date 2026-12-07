
from backend.config.database import get_db_connection
from pgvector.psycopg2 import register_vector
from psycopg2.extras import Json


def create_candidate_and_application(
    job_id: str,
    resume_filename: str,
    resume_information: dict,
):
    """
    Find or create a candidate using their email address,
    then create a separate application for the requested job.
    """

    email = resume_information.get("email")

    if not email or not email.strip():
        raise ValueError("Candidate email is required")

    connection = get_db_connection()
    cursor = None

    try:
        cursor = connection.cursor()

        # 1. Find an existing candidate or create a new candidate.
        candidate_query = """
            INSERT INTO candidates (
                candidate_name,
                email,
                phone
            )
            VALUES (%s, %s, %s)
            ON CONFLICT (normalized_email)
            DO UPDATE SET
                candidate_name = EXCLUDED.candidate_name,
                phone = EXCLUDED.phone,
                updated_at = CURRENT_TIMESTAMP
            RETURNING candidate_id
        """

        cursor.execute(
            candidate_query,
            (
                resume_information.get("candidate_name"),
                email,
                resume_information.get("phone"),
            ),
        )

        candidate_id = cursor.fetchone()[0]

        # 2. Create a separate application for this job.
        application_query = """
            INSERT INTO applications (
                candidate_id,
                job_id,
                resume_filename,
                processing_status
            )
            VALUES (%s, %s, %s, 'PENDING_UPLOAD')
            RETURNING application_id
        """

        cursor.execute(
            application_query,
            (candidate_id, job_id, resume_filename),
        )

        application_id = cursor.fetchone()[0]

        connection.commit()

        return {
            "candidate_id": candidate_id,
            "application_id": application_id,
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


def save_application_and_chunks(
    application_id: int,
    resume_information: dict,
    chunks: list,
):
    """
    Save extracted resume information and vector chunks
    against a specific application.
    """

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
                projects = %s
            WHERE application_id = %s
        """

        cursor.execute(
            application_query,
            (
                resume_information.get("total_experience_years"),
                resume_information.get("skills", []),
                Json(resume_information.get("education", [])),
                Json(resume_information.get("projects", [])),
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
            if (
                "application_id" in chunk
                and int(chunk["application_id"]) != int(application_id)
            ):
                raise ValueError("Application ID mismatch in resume chunk")

            cursor.execute(
                chunk_query,
                (
                    application_id,
                    chunk["chunk_index"],
                    chunk["chunk_text"],
                    chunk["embedding"],
                ),
            )

        # 4. Mark processing as completed.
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
        }

    except Exception:
        connection.rollback()
        raise

    finally:
        if cursor is not None:
            cursor.close()

        connection.close()


def get_application_by_id(application_id: int):
    """
    Retrieve an application together with its candidate information.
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
                a.reviewed_at
            FROM applications a
            JOIN candidates c
                ON a.candidate_id = c.candidate_id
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
            "experience_years": (
                float(row[8]) if row[8] is not None else None
            ),
            "skills": row[9] or [],
            "education": row[10] or [],
            "projects": row[11] or [],
            "processing_status": row[12],
            "review_status": row[13],
            "recruiter_notes": row[14],
            "applied_at": row[15],
            "uploaded_at": row[16],
            "reviewed_at": row[17],
        }

    finally:
        if cursor is not None:
            cursor.close()

        connection.close()


def update_application_decision(
    application_id: int,
    review_status: str,
    recruiter_notes: str,
):
    """
    Update the HR review decision for a specific application.
    """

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
