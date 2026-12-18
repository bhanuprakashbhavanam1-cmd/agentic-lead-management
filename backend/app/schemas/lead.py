from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.domain.enums import LeadCategory, LeadSource, LeadStatus
from app.schemas.common import ORMModel


def _empty_str_to_none(v: Any) -> Any:
    if isinstance(v, str):
        stripped = v.strip()
        return stripped or None
    return v


class LeadCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=64)
    company: str | None = Field(default=None, max_length=160)
    industry: str | None = Field(default=None, max_length=120)
    company_size: str | None = Field(default=None, max_length=64)
    location: str | None = Field(default=None, max_length=160)
    source: LeadSource = LeadSource.WEBSITE
    source_external_id: str | None = Field(default=None, max_length=255)
    requirement: str = Field(min_length=5, max_length=4000)
    budget: str | None = Field(default=None, max_length=120)
    timeline: str | None = Field(default=None, max_length=120)
    preferred_channel: str = Field(default="Email", max_length=40)
    run_qualification_async: bool = True

    @field_validator("name", "requirement", mode="before")
    @classmethod
    def strip_required_strings(cls, v: Any) -> Any:
        return v.strip() if isinstance(v, str) else v

    @field_validator(
        "email",
        "phone",
        "company",
        "industry",
        "company_size",
        "location",
        "source_external_id",
        "budget",
        "timeline",
        mode="before",
    )
    @classmethod
    def normalize_optional_strings(cls, v: Any) -> Any:
        return _empty_str_to_none(v)

    @field_validator("source", mode="before")
    @classmethod
    def normalize_source(cls, v: Any) -> Any:
        if isinstance(v, str):
            lowered = v.strip().lower()
            if lowered == "website":
                return LeadSource.WEBSITE
            if lowered == "instagram":
                return LeadSource.INSTAGRAM
        return v


class LeadUpdate(BaseModel):
    """Editable commercial/contact fields. Protected AI & audit fields are excluded."""

    name: str | None = Field(default=None, min_length=2, max_length=160)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=64)
    company: str | None = Field(default=None, max_length=160)
    industry: str | None = Field(default=None, max_length=120)
    company_size: str | None = Field(default=None, max_length=64)
    location: str | None = Field(default=None, max_length=160)
    requirement: str | None = Field(default=None, min_length=5, max_length=4000)
    budget: str | None = Field(default=None, max_length=120)
    timeline: str | None = Field(default=None, max_length=120)
    preferred_channel: str | None = Field(default=None, max_length=40)
    opted_out: bool | None = None

    @field_validator(
        "email",
        "phone",
        "company",
        "industry",
        "company_size",
        "location",
        "budget",
        "timeline",
        mode="before",
    )
    @classmethod
    def normalize_optional_strings(cls, v: Any) -> Any:
        return _empty_str_to_none(v)


class LeadAssignRequest(BaseModel):
    owner_id: UUID


class LeadQualifyRequest(BaseModel):
    """Optional custom overrides when re-running qualification from the API tester."""

    requirement: str | None = Field(default=None, min_length=5, max_length=4000)
    budget: str | None = Field(default=None, max_length=120)
    timeline: str | None = Field(default=None, max_length=120)
    company: str | None = Field(default=None, max_length=160)
    location: str | None = Field(default=None, max_length=160)

    @field_validator("requirement", "budget", "timeline", "company", "location", mode="before")
    @classmethod
    def normalize_optional_strings(cls, v: Any) -> Any:
        return _empty_str_to_none(v)


class LeadStatusChangeRequest(BaseModel):
    status: LeadStatus
    reason: str | None = Field(default=None, max_length=500)


class LeadNoteCreate(BaseModel):
    content: str = Field(min_length=1, max_length=3000)


class LeadNoteOut(ORMModel):
    id: UUID
    lead_id: UUID
    author_id: UUID | None
    author_name: str
    content: str
    created_at: datetime
    updated_at: datetime


class AIQualificationStructured(BaseModel):
    """Strict structured output validated after LLM extraction."""

    category: Literal["hot", "warm", "cold"]
    score: int = Field(ge=0, le=100)
    confidence: float = Field(ge=0.0, le=1.0)
    requirement: str | None = None
    budget: str | None = None
    timeline: str | None = None
    decision_maker: bool | None = None
    reason: str = Field(min_length=5, max_length=1500)
    signals: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    recommended_action: str = Field(min_length=3, max_length=255)
    human_review_required: bool = False
    human_review_reason: str | None = None
    is_complaint: bool = False
    requests_human: bool = False
    contains_sensitive_or_legal: bool = False


class LeadOut(ORMModel):
    id: UUID
    workspace_id: UUID
    lead_code: str
    name: str
    email: str | None
    phone: str | None
    company: str | None
    industry: str | None
    company_size: str | None
    location: str | None
    preferred_channel: str
    source: str
    source_external_id: str | None
    requirement: str
    budget: str | None
    timeline: str | None
    decision_maker: bool | None
    decision_maker_status: str
    category: LeadCategory | str
    score: int
    confidence: float
    qualification_reason: str | None
    qualification_signals: dict[str, Any]
    recommended_action: str | None
    scoring_rule_version: str
    ai_model_name: str | None
    ai_prompt_version: str | None
    status: LeadStatus | str
    owner_id: UUID | None
    owner_name: str | None = None
    human_review_required: bool
    opted_out: bool
    created_at: datetime
    updated_at: datetime
    notes: list[LeadNoteOut] = Field(default_factory=list)


class DuplicateMatchOut(BaseModel):
    lead_id: UUID
    lead_code: str
    name: str
    email: str | None
    phone: str | None
    match_reason: str


class LeadCreateResponse(BaseModel):
    lead: LeadOut
    workflow_execution_id: UUID | None = None
    qualification_status: str
    potential_duplicates: list[DuplicateMatchOut] = Field(default_factory=list)
