
from backend.services.resume_processor import process_resume
from backend.repositories.resume_repository import save_resume_chunks


resume_text = """
Worked as a Java Backend Developer for 4 years.

Skills:
Java, Spring Boot, REST APIs, Microservices,
PostgreSQL, Redis and Kafka.

Projects:
Developed REST APIs using Spring Boot.
Implemented authentication using JWT.
"""

chunks = process_resume(
    resume_text=resume_text,
    job_id="JOB-101",
    candidate_id=1
)

saved_count = save_resume_chunks(chunks)

print("Chunks generated:", len(chunks))
print("Chunks saved:", saved_count)
