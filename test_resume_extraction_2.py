
from backend.services.resume_information_extractor import (
    extract_resume_information
)

resume_text = """
John Smith
Email: john.smith@example.com
Phone: +1 555 123 4567

Professional Summary:
Java Backend Developer with 5 years of experience
building scalable backend applications.

Technical Skills:
Java, Spring Boot, Spring Security, Hibernate,
REST APIs, Microservices, MySQL, PostgreSQL,
Redis, Kafka, Docker, AWS, Git, JWT.

Education:
Bachelor of Technology in Computer Science
ABC University
Graduated: 2020

Projects:

1. Employee Management System
Developed REST APIs using Spring Boot.
Implemented JWT authentication and role-based access control.

2. E-commerce Platform
Designed microservices using Java and Spring Boot.
Integrated Redis caching and Kafka messaging.
Deployed services using Docker and AWS.
"""

result = extract_resume_information(resume_text)

print(result.model_dump_json(indent=2))
