from backend.services.semantic_search import search_resume_chunks
from backend.services.candidate_search_ranker import rank_candidates_by_similarity

results = search_resume_chunks(
    query="Java developer with Spring Boot and REST API experience",
    job_id="JOB-101",
    limit=None
)

candidates = rank_candidates_by_similarity(results)

for candidate in candidates:
    print("\nCandidate:", candidate["candidate_id"])
    print("Name:", candidate["candidate_name"])
    print("Experience:", candidate["experience_years"])
    print("Skills:", candidate["skills"])
    print("Best similarity:", candidate["best_similarity"])
    print("Matching chunks:", len(candidate["matching_chunks"]))