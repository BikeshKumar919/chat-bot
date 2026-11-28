from backend.services.candidate_evaluator import evaluate_candidate

result = evaluate_candidate(
    candidate_id=1,
    job_id="JOB-101"
)

print("\n===== CANDIDATE EVALUATION =====")

print(result)