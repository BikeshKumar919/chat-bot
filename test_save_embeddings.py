
from backend.services.resume_processor import process_resume
from backend.repositories.resume_repository import save_application_and_chunks


resume_text = """
Worked as a Java Backend Developer for 4 years.

Skills:
Java, Spring Boot, REST APIs, Microservices,
PostgreSQL, Redis and Kafka.

Projects:
Developed REST APIs using Spring Boot.
Implemented authentication using JWT.
"""

application_id = 1
processed = process_resume(
    resume_text=resume_text,
    application_id=application_id,
)

saved = save_application_and_chunks(
    application_id=application_id,
    resume_information=processed["resume_information"],
    chunks=processed["chunks"],
)

print("Chunks generated:", len(processed["chunks"]))
print("Chunks saved:", saved["chunks_saved"])
