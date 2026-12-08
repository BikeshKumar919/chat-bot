
def rank_candidates_by_similarity(search_results: list) -> list:

    application_scores = {}

    for result in search_results:

        application_id = result["application_id"]
        similarity = 1 - result["distance"]

        if application_id not in application_scores:

            application_scores[application_id] = {
                "application_id": application_id,
                "candidate_id": result["candidate_id"],

                # Preserve candidate profile
                "candidate_name": result.get("candidate_name"),
                "email": result.get("email"),
                "phone": result.get("phone"),

                # Preserve application-specific information
                "experience_years": result.get("experience_years"),
                "skills": result.get("skills") or [],
                "education": result.get("education") or [],
                "projects": result.get("projects") or [],
                "review_status": result.get("review_status", "PENDING"),

                # Semantic search information
                "best_similarity": similarity,
                "matching_chunks": []
            }

        application = application_scores[application_id]

        application["best_similarity"] = max(
            application["best_similarity"],
            similarity
        )

        application["matching_chunks"].append({
            "chunk_index": result["chunk_index"],
            "chunk_text": result["chunk_text"],
            "similarity": similarity
        })

    ranked_applications = list(application_scores.values())

    ranked_applications.sort(
        key=lambda item: item["best_similarity"],
        reverse=True
    )

    for rank, application in enumerate(ranked_applications, start=1):
        application["rank"] = rank

    return ranked_applications
