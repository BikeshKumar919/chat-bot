
from typing import Optional

from pydantic import (
    BaseModel,
    Field,
    field_validator
)


class Project(BaseModel):
    name: Optional[str] = None
    description: str


class Education(BaseModel):
    degree: Optional[str] = None
    institution: Optional[str] = None
    graduation_year: Optional[str] = None


class ResumeInformation(BaseModel):
    candidate_name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None

    total_experience_years: Optional[float] = Field(default=None, allow_inf_nan=False)

    skills: Optional[list[str]] = Field(default_factory=list)

    education: Optional[list[Education]] = Field(default_factory=list)

    projects: Optional[list[Project]] = Field(default_factory=list)

    @field_validator(
        "skills",
        "education",
        "projects",
        mode="before"
    )
    @classmethod
    def convert_none_to_empty_list(cls, value):
        if value is None:
            return []
        return value
