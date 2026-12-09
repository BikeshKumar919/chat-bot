from backend.services.candidate_evaluator import (
    get_application_resume_chunks
)

query = """
Java developer with experience in Java, Spring,
Hibernate, REST APIs, backend development,
software applications and technical projects.
"""

chunks = get_application_resume_chunks(
    application_id=1,
    query=query,
    limit=8
)

print("\n===== SEMANTIC RETRIEVAL RESULTS =====")

for chunk in chunks:
    print("\n--------------------------------")
    print("Chunk Index:", chunk["chunk_index"])
    print("Similarity:", round(chunk["similarity"], 4))
    print("Content:")
    print(chunk["chunk_text"][:500])