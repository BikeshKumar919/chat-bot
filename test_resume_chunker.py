
from backend.services.resume_chunker import chunk_resume_text


resume_text = """
Experience:
Worked as a Java Backend Developer for 4 years.

Technical Skills:
Java, Spring Boot, Spring Security, REST APIs,
Microservices, PostgreSQL, Redis and Kafka.

Projects:
Developed REST APIs using Spring Boot.
Implemented authentication using JWT.
Designed microservices using Kafka.
Optimized PostgreSQL database queries.

Education:
Bachelor of Technology in Computer Science.
"""

chunks = chunk_resume_text(
    resume_text,
    chunk_size=200,
    chunk_overlap=40
)

print("Total chunks:", len(chunks))

for chunk in chunks:
    print("\n----------------------------")
    print("Chunk index:", chunk["chunk_index"])
    print("Chunk text:", chunk["chunk_text"])
