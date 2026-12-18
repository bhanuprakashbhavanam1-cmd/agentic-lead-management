from typing import Any

from pydantic import BaseModel, EmailStr, Field

from app.domain.enums import LeadSource
from app.schemas.lead import LeadCreate


class WebsiteWebhookPayload(BaseModel):
    event_id: str | None = Field(default=None, max_length=255)
    name: str = Field(min_length=2, max_length=160)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=64)
    company: str | None = Field(default=None, max_length=160)
    location: str | None = Field(default=None, max_length=160)
    requirement: str = Field(min_length=3, max_length=4000)
    budget: str | None = Field(default=None, max_length=120)
    timeline: str | None = Field(default=None, max_length=120)
    metadata: dict[str, Any] = Field(default_factory=dict)


def normalize_website_payload(payload: WebsiteWebhookPayload) -> LeadCreate:
    return LeadCreate(
        name=payload.name,
        email=payload.email,
        phone=payload.phone,
        company=payload.company,
        location=payload.location,
        source=LeadSource.WEBSITE,
        source_external_id=payload.event_id,
        requirement=payload.requirement,
        budget=payload.budget,
        timeline=payload.timeline,
        preferred_channel="Email",
    )
