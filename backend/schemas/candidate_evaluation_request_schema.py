from pydantic import BaseModel, Field


class CandidateEvaluationRequest(BaseModel):

    job_id: str = Field(
        min_length=1,
        description="Job ID against which the candidate should be evaluated"
    )