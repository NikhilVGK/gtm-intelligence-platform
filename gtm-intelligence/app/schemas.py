from datetime import datetime
from pydantic import BaseModel, ConfigDict, EmailStr, Field

class LeadCreate(BaseModel):
    email: EmailStr
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    company: str = Field(min_length=1, max_length=200)
    job_title: str = Field(default="", max_length=160)
    company_size: int = Field(default=0, ge=0, le=10_000_000)
    source: str = Field(default="unknown", max_length=80)
    engagement_score: float = Field(default=0, ge=0, le=10)

class LeadUpdate(BaseModel):
    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    last_name: str | None = Field(default=None, min_length=1, max_length=100)
    company: str | None = Field(default=None, min_length=1, max_length=200)
    job_title: str | None = Field(default=None, max_length=160)
    company_size: int | None = Field(default=None, ge=0, le=10_000_000)
    source: str | None = Field(default=None, max_length=80)
    engagement_score: float | None = Field(default=None, ge=0, le=10)
    status: str | None = Field(default=None, max_length=40)

class LeadRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: EmailStr
    first_name: str
    last_name: str
    company: str
    job_title: str
    company_size: int
    source: str
    engagement_score: float
    lead_score: int
    status: str
    enrichment_data: str
    created_at: datetime
    updated_at: datetime
