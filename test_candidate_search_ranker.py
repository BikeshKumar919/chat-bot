
from backend.services.candidate_search_ranker import (
    rank_candidates_by_similarity
)

search_results = [
    {
        "application_id": 101,
        "candidate_id": 1,
        "chunk_index": 0,
        "chunk_text": "Java Spring Boot REST APIs",
        "distance": 0.09
    },
    {
        "application_id": 101,
        "candidate_id": 1,
        "chunk_index": 1,
        "chunk_text": "React frontend development",
        "distance": 0.70
    },
    {
        "application_id": 102,
        "candidate_id": 2,
        "chunk_index": 0,
        "chunk_text": "Java microservices and Kafka",
        "distance": 0.20
    },
    {
        "application_id": 102,
        "candidate_id": 2,
        "chunk_index": 1,
        "chunk_text": "REST API development",
        "distance": 0.15
    },
    {
        "application_id": 103,
        "candidate_id": 3,
        "chunk_index": 0,
        "chunk_text": "Flutter mobile applications",
        "distance": 0.60
    }
]

ranked = rank_candidates_by_similarity(search_results)

print("\nCANDIDATE RANKING")
print("=" * 50)

for candidate in ranked:
    print(
        f"Rank: {candidate['rank']} | "
        f"Candidate: {candidate['candidate_id']} | "
        f"Best similarity: "
        f"{candidate['best_similarity']:.2%} | "
        f"Matching chunks: {len(candidate['matching_chunks'])}"
    )
