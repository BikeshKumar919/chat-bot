
from backend.services.semantic_search import search_resume_chunks


# query = "Experience developing REST APIs using Java and Spring Boot."
# query = "Java developer experienced in building backend web services."
query = "Experience with distributed systems, messaging and database optimization."

job_id = "JOB-101"

results = search_resume_chunks(
    query=query,
    job_id=job_id,
    limit=5
)

print("\nSEMANTIC SEARCH RESULTS")
print("=" * 60)

for result in results:
    similarity = 1 - result["distance"]

    print("\nCandidate ID:", result["candidate_id"])
    print("Chunk index:", result["chunk_index"])
    print("Cosine distance:", round(result["distance"], 4))
    print("Cosine similarity:", round(similarity, 4))
    print("Resume text:", result["chunk_text"])
