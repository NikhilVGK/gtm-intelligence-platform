from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator

# Columns that cannot be NULL in the database. PATCH must not set them to null.
NON_NULLABLE_FIELDS = {
    "first_name", "last_name", "company", "job_title",
    "company_size", "source", "engagement_score", "status",
}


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

    @model_validator(mode="after")
    def reject_null_for_required_fields(self):
        for name in NON_NULLABLE_FIELDS:
            if name in self.model_fields_set and getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null")
        return self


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


class WebhookEvent(BaseModel):
    event_id: str = Field(min_length=1, max_length=200)
    lead: LeadCreate
