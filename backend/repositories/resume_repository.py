from backend.config.database import get_db_connection
from pgvector.psycopg2 import register_vector
from psycopg2.extras import Json


def save_candidate_and_chunks(
    candidate_id: int, resume_information: dict, chunks: list
):
    connection = get_db_connection()
    cursor = None

    try:
        register_vector(connection)
        cursor = connection.cursor()

        # 1. Update structured candidate information
        candidate_query = """
            UPDATE candidates
            SET
                candidate_name = %s,
                email = %s,
                phone = %s,
                extracted_experience = %s,
                extracted_skills = %s,
                education = %s,
                projects = %s
            WHERE candidate_id = %s
        """

        cursor.execute(
            candidate_query,
            (
                resume_information.get("candidate_name"),
                resume_information.get("email"),
                resume_information.get("phone"),
                resume_information.get("total_experience_years"),
                resume_information.get("skills", []),
                Json(resume_information.get("education", [])),
                Json(resume_information.get("projects", [])),
                candidate_id,
            ),
        )

        if cursor.rowcount != 1:
            raise ValueError(f"Candidate {candidate_id} does not exist")

        # Remove previous chunks for this candidate and job
        delete_query = """
            DELETE FROM resume_chunks
            WHERE candidate_id = %s
            AND job_id = %s
        """

        if chunks:
            cursor.execute(delete_query, (candidate_id, chunks[0]["job_id"]))

        # 2. Insert resume chunks and embeddings
        chunk_query = """
            INSERT INTO resume_chunks (
                job_id,
                candidate_id,
                chunk_index,
                chunk_text,
                embedding
            )
            VALUES (%s, %s, %s, %s, %s)
        """

        for chunk in chunks:
            if int(chunk["candidate_id"]) != int(candidate_id):
                raise ValueError("Candidate ID mismatch in resume chunk")

            cursor.execute(
                chunk_query,
                (
                    chunk["job_id"],
                    candidate_id,
                    chunk["chunk_index"],
                    chunk["chunk_text"],
                    chunk["embedding"],
                ),
            )

        # 3. Commit both operations
        connection.commit()

        return {
            "candidate_id": candidate_id,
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


def create_candidate_and_chunks(
    job_id: str, resume_filename: str, resume_information: dict, chunks: list
):
    connection = get_db_connection()
    cursor = None

    try:
        register_vector(connection)
        cursor = connection.cursor()

        # 1. Create candidate and get generated ID
        candidate_query = """
            INSERT INTO candidates (
                job_id,
                resume_filename,
                candidate_name,
                email,
                phone,
                extracted_experience,
                extracted_skills,
                education,
                projects
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING candidate_id
        """

        cursor.execute(
            candidate_query,
            (
                job_id,
                resume_filename,
                resume_information.get("candidate_name"),
                resume_information.get("email"),
                resume_information.get("phone"),
                resume_information.get("total_experience_years"),
                resume_information.get("skills", []),
                Json(resume_information.get("education", [])),
                Json(resume_information.get("projects", [])),
            ),
        )

        candidate_id = cursor.fetchone()[0]

        # 2. Insert resume chunks
        chunk_query = """
            INSERT INTO resume_chunks (
                job_id,
                candidate_id,
                chunk_index,
                chunk_text,
                embedding
            )
            VALUES (%s, %s, %s, %s, %s)
        """

        for chunk in chunks:
            cursor.execute(
                chunk_query,
                (
                    job_id,
                    candidate_id,
                    chunk["chunk_index"],
                    chunk["chunk_text"],
                    chunk["embedding"],
                ),
            )

        # 3. Commit everything
        connection.commit()

        return {
            "candidate_id": candidate_id,
            "profile_saved": True,
            "chunks_saved": len(chunks),
        }

    except Exception:
        connection.rollback()
        raise

    finally:
        if cursor is not None:
            cursor.close()

        connection.close()


def get_candidate_by_id(candidate_id: int):
    connection = get_db_connection()
    cursor = None

    try:
        cursor = connection.cursor()

        sql = """
            SELECT
                candidate_id,
                job_id,
                resume_filename,
                candidate_name,
                email,
                phone,
                extracted_experience,
                extracted_skills,
                education,
                projects,
                uploaded_at,
                review_status,
                recruiter_notes,
                reviewed_at
            FROM candidates
            WHERE candidate_id = %s;
        """

        cursor.execute(sql, (candidate_id,))
        row = cursor.fetchone()

        if row is None:
            return None

        return {
            "candidate_id": row[0],
            "job_id": row[1],
            "resume_filename": row[2],
            "candidate_name": row[3],
            "email": row[4],
            "phone": row[5],
            "experience_years": float(row[6]) if row[6] is not None else None,
            "skills": row[7] or [],
            "education": row[8] or [],
            "projects": row[9] or [],
            "uploaded_at": row[10],
            "review_status": row[11],
            "recruiter_notes": row[12],
            "reviewed_at": row[13]
        }

    finally:
        if cursor is not None:
            cursor.close()

        connection.close()


def update_candidate_decision(candidate_id, review_status, recruiter_notes):
    connection = get_db_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            UPDATE candidates
            SET
                review_status = %s,
                recruiter_notes = %s,
                reviewed_at = CURRENT_TIMESTAMP
            WHERE candidate_id = %s
            RETURNING
                candidate_id,
                review_status,
                recruiter_notes,
                reviewed_at
            """,
            (review_status, recruiter_notes, candidate_id),
        )

        result = cursor.fetchone()

        connection.commit()

        return result

    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()
        connection.close()
