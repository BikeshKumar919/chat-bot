from typing import Optional
from pydantic import BaseModel, Field


class CandidateEvaluationRequest(BaseModel):
    notes: Optional[str] = Field(
        default=None,
        description="Optional evaluation context; job_id is resolved from application_id"
    )
