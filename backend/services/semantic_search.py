
from backend.config.database import get_db_connection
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
                c.candidate_id,
                c.candidate_name,
                c.email,
                c.phone,
                c.extracted_experience,
                c.extracted_skills,
                c.education,
                c.projects,
                c.review_status,
                rc.chunk_index,
                rc.chunk_text,
                rc.embedding <=> %s AS distance
            FROM resume_chunks rc
            JOIN candidates c
                ON rc.candidate_id = c.candidate_id
            WHERE rc.job_id = %s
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
            matches.append({
                "candidate_id": row[0],
                "candidate_name": row[1],
                "email": row[2],
                "phone": row[3],
                "experience_years": (
                    float(row[4]) if row[4] is not None else None
                ),
                "skills": row[5] or [],
                "education": row[6] or [],
                "projects": row[7] or [],
                "review_status": row[8],
                "chunk_index": row[9],
                "chunk_text": row[10],
                "distance": float(row[11])
            })

        return matches

    finally:
        if cursor is not None:
            cursor.close()

        connection.close()
