
from backend.services.resume_processor import process_resume
from backend.repositories.resume_repository import (
    save_candidate_and_chunks
)

resume_text = """
John Smith
Email: john.smith@example.com
Phone: +1 555 123 4567

Java Backend Developer with 5 years of experience.

Skills:
Java, Spring Boot, REST APIs, Kafka, PostgreSQL.

Projects:
Developed REST APIs using Spring Boot.
Implemented authentication using JWT.
"""

candidate_id = 1
job_id = "JOB-101"

# Process the resume
processed = process_resume(
    resume_text=resume_text,
    job_id=job_id,
    candidate_id=str(candidate_id)
)

# Save profile and chunks
result = save_candidate_and_chunks(
    candidate_id=candidate_id,
    resume_information=processed["resume_information"],
    chunks=processed["chunks"]
)

print(result)
