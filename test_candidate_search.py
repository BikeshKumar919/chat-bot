
from backend.services.candidate_search import (
    search_and_rank_candidates
)


results = search_and_rank_candidates(
    query="Experience developing REST APIs using Java and Spring Boot.",
    job_id="JOB-101"
)

print("\nJOB-BASED CANDIDATE SEARCH")
print("=" * 60)

print("Job ID:", results["job_id"])
print("Total chunks matched:", results["total_chunks_matched"])
print("Total candidates found:", results["total_candidates_found"])

for candidate in results["candidates"]:

    print("\n------------------------------")

    print("Rank:", candidate["rank"])
    print("Candidate ID:", candidate["candidate_id"])

    print(
        "Best similarity:",
        f"{candidate['best_similarity']:.2%}"
    )

    print(
        "Matching chunks:",
        len(candidate["matching_chunks"])
    )

    print("\nBest matching evidence:")

    best_chunk = max(
        candidate["matching_chunks"],
        key=lambda chunk: chunk["similarity"]
    )

    print(best_chunk["chunk_text"])
