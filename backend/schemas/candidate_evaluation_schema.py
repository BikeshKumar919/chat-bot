from typing import Literal, Optional
from pydantic import BaseModel, Field


class EvidenceItem(BaseModel):

    point: str = Field(
        description="A specific observation about the candidate"
    )

    evidence_status: Literal[
        "SUPPORTED",
        "NOT_FOUND",
        "UNCLEAR"
    ]

    evidence_quote: Optional[str] = Field(
        description="Exact resume text supporting the observation, or null"
    )

    chunk_index: Optional[int] = Field(
        description="Source resume chunk index, or null"
    )


class CandidateEvaluation(BaseModel):

    assessment_summary: str = Field(
        description="Overall evidence-based assessment"
    )

    relevant_experience: list[EvidenceItem] = Field(
        description="Relevant experience findings. Return an empty list only when no relevant experience can be established."
    )

    strengths: list[EvidenceItem] = Field(
        description="Evidence-supported candidate strengths"
    )

    potential_gaps: list[EvidenceItem] = Field(
        description="Required or preferred qualifications that are not established or remain unclear"
    )

    interview_questions: list[str] = Field(
        description="At least three relevant interview questions"
    )

    evaluation_limitations: list[str] = Field(
    default_factory=list,
    description="Limitations caused by missing or insufficient information"
)