
from backend.services.resume_chunker import chunk_resume_text
from backend.services.embedding_service import generate_embeddings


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

texts = [chunk["chunk_text"] for chunk in chunks]

embeddings = generate_embeddings(texts)

print("Total chunks:", len(chunks))
print("Embedding shape:", embeddings.shape)

for index, embedding in enumerate(embeddings):
    print(f"\nChunk {index}")
    print("Vector dimensions:", len(embedding))
    print("First 5 values:", embedding[:5])
