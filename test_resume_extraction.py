
from backend.services.resume_information_extractor import (
    extract_resume_information
)

resume_text = """
Worked as a Java Backend Developer for 4 years.

Skills:
Java, Spring Boot, REST APIs, Microservices,
PostgreSQL, Redis and Kafka.

Projects:
Developed REST APIs using Spring Boot.
Implemented authentication using JWT.
"""

result = extract_resume_information(resume_text)

print(result.model_dump_json(indent=2))
