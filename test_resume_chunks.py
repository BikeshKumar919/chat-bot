from backend.services.semantic_search import search_resume_chunks

results = search_resume_chunks(
    query="Java developer with Spring Boot, REST APIs and Microservices experience",
    job_id="JOB-101",
    limit=5
)

for result in results:
    print(result)