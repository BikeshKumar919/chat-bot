from backend.services.candidate_evaluator import evaluate_candidate

result = evaluate_candidate(
    application_id=1
)

print("\n===== CANDIDATE EVALUATION =====")

print(result)