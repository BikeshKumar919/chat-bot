from typing import Optional

from pydantic import BaseModel, Field


class PublicApplicationCreateRequest(BaseModel):
    job_id: str = Field(min_length=1, max_length=50)
    candidate_name: str = Field(min_length=2, max_length=255)
    email: str = Field(min_length=3, max_length=255)
    phone: Optional[str] = Field(default=None, max_length=50)


class PublicUploadUrlRequest(BaseModel):
    upload_token: str = Field(min_length=10)
    filename: str = Field(min_length=5, max_length=255)
    content_type: Optional[str] = Field(default=None, max_length=120)


class PublicConfirmUploadRequest(BaseModel):
    upload_ticket: str = Field(min_length=10)
    upload_token: str = Field(min_length=10)
    object_key: str = Field(min_length=5, max_length=500)
    filename: str = Field(min_length=5, max_length=255)
