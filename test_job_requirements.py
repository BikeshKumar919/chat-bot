from backend.services.candidate_search import get_job_requirements

requirements = get_job_requirements("JOB-101")

print(requirements)