from backend.services.candidate_evaluator import evaluate_candidate

result = evaluate_candidate(
    application_id=1
)

print("\n===== MULTI-CHUNK CANDIDATE EVALUATION =====")

print("Application ID:", result["application_id"])
print("Candidate ID:", result["candidate_id"])
print("Job ID:", result["job_id"])

evaluation = result["evaluation"]

print("\nAssessment Summary:")
print(evaluation["assessment_summary"])

for section in [
    "relevant_experience",
    "strengths",
    "potential_gaps"
]:
    print(f"\n===== {section.upper()} =====")

    for item in evaluation[section]:
        print("\nPoint:", item["point"])
        print("Status:", item["evidence_status"])
        print("Quote:", item["evidence_quote"])
        print("Chunk:", item["chunk_index"])

print("\n===== INTERVIEW QUESTIONS =====")

for question in evaluation["interview_questions"]:
    print("-", question)

print("\n===== EVALUATION LIMITATIONS =====")

for limitation in evaluation["evaluation_limitations"]:
    print("-", limitation)