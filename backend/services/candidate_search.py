
from backend.services.semantic_search import search_resume_chunks

from backend.services.candidate_search_ranker import (
    rank_candidates_by_similarity
)
from backend.services.semantic_search import search_resume_chunks

from backend.services.candidate_search_ranker import (
    rank_candidates_by_similarity
)


def search_and_rank_candidates(job_id: str):

    # Step 1: Retrieve job requirements
    job_requirements = get_job_requirements(job_id)

    # Step 2: Retrieve semantic search results
    search_results = search_resume_chunks(
        query=job_requirements["description"],
        job_id=job_id,
        limit=None
    )

    # Step 3: Group chunks by candidate
    candidates = rank_candidates_by_similarity(search_results)

    # Step 4: Calculate qualification and final scores
    for candidate in candidates:

        qualification = calculate_qualification_score(
            candidate,
            job_requirements
        )

        candidate.update(qualification)

        # Convert semantic similarity from 0-1 to 0-100
        semantic_score = max(
            0.0,
            min(100.0, candidate["best_similarity"] * 100)
        )

        candidate["semantic_score"] = round(semantic_score, 2)

        qualification_score = candidate["qualification_score"]

        if qualification_score is not None:

            final_score = (
                semantic_score * 0.30
                + qualification_score * 0.70
            )

            candidate["final_score"] = round(final_score, 2)

        else:
            # Experience information is unavailable.
            # Do not silently assign an experience score.
            candidate["final_score"] = None

        # Keep only the three strongest matching excerpts
        candidate["matching_chunks"].sort(
            key=lambda chunk: chunk["similarity"],
            reverse=True
        )

        candidate["matching_chunks"] = candidate[
            "matching_chunks"
        ][:3]

    # Step 5: Rank candidates by final score
    # Candidates without a final score appear last.
    candidates.sort(
        key=lambda candidate: (
            candidate["final_score"] is not None,
            candidate["final_score"] or 0
        ),
        reverse=True
    )

    for rank, candidate in enumerate(candidates, start=1):
        candidate["rank"] = rank

    return {
        "job_id": job_id,
        "total_chunks_matched": len(search_results),
        "total_candidates_found": len(candidates),
        "candidates": candidates
    }



from backend.config.database import get_db_connection


def get_job_requirements(job_id: str) -> dict:
    connection = get_db_connection()
    cursor = None

    try:
        cursor = connection.cursor()

        sql = """
            SELECT
                title,
                description,
                required_skills,
                preferred_skills,
                minimum_experience
            FROM jobs
            WHERE job_id = %s;
        """

        cursor.execute(sql, (job_id,))
        result = cursor.fetchone()

        if result is None:
            raise ValueError(f"Job not found: {job_id}")

        return {
            "title": result[0],
            "description": result[1],
            "required_skills": result[2] or [],
            "preferred_skills": result[3] or [],
            "minimum_experience": (
                float(result[4]) if result[4] is not None else 0.0
            )
        }

    finally:
        if cursor is not None:
            cursor.close()

        connection.close()




def calculate_qualification_score(
    candidate: dict,
    job_requirements: dict
) -> dict:

    candidate_skills = candidate.get("skills") or []

    required_skills = job_requirements["required_skills"]
    preferred_skills = job_requirements["preferred_skills"]
    required_experience = job_requirements["minimum_experience"]

    # Normalize skills for case-insensitive comparison
    candidate_skills_lower = {
        skill.strip().lower() for skill in candidate_skills
    }

    matched_required = [
        skill for skill in required_skills
        if skill.strip().lower() in candidate_skills_lower
    ]

    missing_required = [
        skill for skill in required_skills
        if skill.strip().lower() not in candidate_skills_lower
    ]

    matched_preferred = [
        skill for skill in preferred_skills
        if skill.strip().lower() in candidate_skills_lower
    ]

    # Calculate skill scores
    required_score = (
        len(matched_required) / len(required_skills) * 100
        if required_skills else 100.0
    )

    preferred_score = (
        len(matched_preferred) / len(preferred_skills) * 100
        if preferred_skills else 100.0
    )

    # Calculate experience score
    candidate_experience = candidate.get("experience_years")

    experience_score = None

    if candidate_experience is not None:
        if required_experience <= 0:
            experience_score = 100.0
        else:
            experience_score = min(
                candidate_experience / required_experience,
                1.0
            ) * 100

    # Calculate qualification score
    # If experience is unavailable, do not silently treat it as zero.
    qualification_score = None

    if experience_score is not None:
        qualification_score = (
            required_score * 0.50
            + preferred_score * 0.15
            + experience_score * 0.35
        )

    return {
        "matched_required_skills": matched_required,
        "missing_required_skills": missing_required,
        "matched_preferred_skills": matched_preferred,
        "required_skill_score": round(required_score, 2),
        "preferred_skill_score": round(preferred_score, 2),
        "candidate_experience_years": candidate_experience,
        "required_experience_years": required_experience,
        "experience_score": (
            round(experience_score, 2)
            if experience_score is not None else None
        ),
        "qualification_score": (
            round(qualification_score, 2)
            if qualification_score is not None else None
        )
    }
