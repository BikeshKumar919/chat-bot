from backend.services.candidate_search import (
    search_and_rank_candidates
)

results = search_and_rank_candidates(
    query=(
        "Java developer with Spring Boot, REST APIs, "
        "Microservices, Kafka and database experience"
    ),
    job_id="JOB-101"
)

print("\nFINAL CANDIDATE RANKING")

for candidate in results["candidates"]:

    print("\n-----------------------------")

    print("Rank:", candidate["rank"])
    print("Candidate ID:", candidate["candidate_id"])
    print("Name:", candidate["candidate_name"])

    print("Experience:", candidate["candidate_experience_years"])

    print("Matched required skills:",
          candidate["matched_required_skills"])

    print("Missing required skills:",
          candidate["missing_required_skills"])

    print("Matched preferred skills:",
          candidate["matched_preferred_skills"])

    print("Semantic score:", candidate["semantic_score"])
    print("Qualification score:", candidate["qualification_score"])
    print("Final score:", candidate["final_score"])

    print("Matching excerpts:",
          len(candidate["matching_chunks"]))