from typing import Literal, Optional
from pydantic import BaseModel, Field


class CandidateDecisionRequest(BaseModel):
    review_status: Literal[
        "PENDING",
        "SHORTLISTED",
        "REJECTED",
        "ON_HOLD"
    ]

    recruiter_notes: Optional[str] = Field(
        default=None,
        max_length=2000
    )