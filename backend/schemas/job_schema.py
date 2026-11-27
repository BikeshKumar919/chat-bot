
from pydantic import BaseModel, Field


class JobCreateRequest(BaseModel):
    title: str = Field(min_length=2, max_length=255)
    description: str = Field(min_length=10)

    required_skills: list[str] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)

    minimum_experience: float | None = Field(
        default=None,
        ge=0,
        le=99.9
    )
