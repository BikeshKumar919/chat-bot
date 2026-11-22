from backend.services.candidate_search import (
    get_job_requirements,
    calculate_qualification_score
)

requirements = get_job_requirements("JOB-101")

candidate = {
    "skills": ["Java", "Spring Boot", "REST APIs", "Kafka"],
    "experience_years": 5.0
}

result = calculate_qualification_score(
    candidate,
    requirements
)

print(result)