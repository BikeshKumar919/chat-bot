from math import isfinite

from backend.config.database import get_db_connection
from backend.repositories.resume_repository import read_experience
from backend.services.embedding_service import generate_embeddings

from pgvector.psycopg2 import register_vector


def search_resume_chunks(
    query: str,
    job_id: str,
    limit: int | None = None
):
    # Step 1: Generate embedding for search query
    query_embedding = generate_embeddings([query])[0]

    # Step 2: Connect to PostgreSQL
    connection = get_db_connection()
    cursor = None

    try:
        register_vector(connection)

        cursor = connection.cursor()

        # Step 3: Search matching chunks and retrieve candidate profiles
        sql = """
            SELECT
                a.application_id,
                c.candidate_id,
                c.candidate_name,
                c.email,
                c.phone,
                a.extracted_experience,
                a.extracted_skills,
                a.education,
                a.projects,
                a.review_status,
                rc.chunk_index,
                rc.chunk_text,
                rc.embedding <=> %s AS distance
            FROM resume_chunks rc
            JOIN applications a
                ON rc.application_id = a.application_id
            JOIN candidates c
                ON a.candidate_id = c.candidate_id
            WHERE a.job_id = %s
            ORDER BY rc.embedding <=> %s
            LIMIT %s;
        """

        cursor.execute(
            sql,
            (
                query_embedding,
                job_id,
                query_embedding,
                limit
            )
        )

        results = cursor.fetchall()

        # Step 4: Convert results into dictionaries
        matches = []

        for row in results:
            # A zero embedding can produce an undefined cosine distance.
            distance = float(row[12]) if row[12] is not None else None
            if distance is None or not isfinite(distance):
                continue

            matches.append({
                "application_id": row[0],
                "candidate_id": row[1],
                "candidate_name": row[2],
                "email": row[3],
                "phone": row[4],
                "experience_years": read_experience(row[5]),
                "skills": row[6] or [],
                "education": row[7] or [],
                "projects": row[8] or [],
                "review_status": row[9],
                "chunk_index": row[10],
                "chunk_text": row[11],
                "distance": distance
            })

        return matches

    finally:
        if cursor is not None:
            cursor.close()

        connection.close()
