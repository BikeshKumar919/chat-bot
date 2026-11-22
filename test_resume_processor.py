
from backend.services.resume_processor import process_resume

resume_text = """
John Smith
Email: john.smith@example.com

Java Backend Developer with 5 years of experience.

Skills:
Java, Spring Boot, REST APIs, Kafka, PostgreSQL.

Projects:
Developed REST APIs using Spring Boot.
Implemented authentication using JWT.
"""

result = process_resume(
    resume_text=resume_text,
    job_id="JOB-101",
    candidate_id="1"
)

print("\n--- STRUCTURED RESUME INFORMATION ---")
print(result["resume_information"])

print("\n--- PROCESSED CHUNKS ---")
for chunk in result["chunks"]:
    print("Chunk index:", chunk["chunk_index"])
    print("Candidate ID:", chunk["candidate_id"])
    print("Embedding dimensions:", len(chunk["embedding"]))
