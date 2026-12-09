
from backend.services.resume_information_extractor import extract_resume_information
from backend.services.resume_processor import process_resume
from backend.repositories.resume_repository import (
    create_candidate_and_application,
    save_application_and_chunks,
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

job_id = "JOB-101"
info = extract_resume_information(resume_text)
created = create_candidate_and_application(
    job_id=job_id,
    resume_filename="john_smith.pdf",
    resume_information=info.model_dump(),
    processing_status="PROCESSING",
    uploaded_at_now=True,
    allow_email_name_fallback=True,
)
application_id = created["application_id"]

# Process the resume without duplicate LLM call
processed = process_resume(
    resume_text=resume_text,
    application_id=application_id,
    resume_information=info,
)

# Save application details and chunks
result = save_application_and_chunks(
    application_id=application_id,
    resume_information=processed["resume_information"],
    chunks=processed["chunks"],
)

print(result)
