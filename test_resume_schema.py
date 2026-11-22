
from backend.schemas.resume_schema import ResumeInformation

data = {
    "candidate_name": None,
    "email": None,
    "total_experience_years": 4,
    "skills": [
        "Java",
        "Spring Boot",
        "REST APIs",
        "Kafka"
    ],
    "education": [],
    "projects": [
        {
            "name": None,
            "description": "Developed REST APIs using Spring Boot."
        }
    ]
}

resume = ResumeInformation(**data)

print(resume.model_dump_json(indent=2))

from backend.schemas.resume_schema import ResumeInformation

data = {
    "candidate_name": None,
    "email": None,
    "total_experience_years": 4,
    "skills": [
        "Java",
        "Spring Boot",
        "REST APIs",
        "Kafka"
    ],
    "education": [],
    "projects": [
        {
            "name": None,
            "description": "Developed REST APIs using Spring Boot."
        }
    ]
}

resume = ResumeInformation(**data)

print(resume.model_dump_json(indent=2))
