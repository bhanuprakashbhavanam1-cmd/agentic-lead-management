
from app.database.session import SessionLocal
from app.schemas.lead import LeadCreate
from app.domain.enums import LeadSource
from app.services.ingestion_service import IngestionService

db = SessionLocal()

email = "crosschannel.assessment@example.com"

instagram_lead = LeadCreate(
    name="Cross Channel Test Prospect",
    email=email,
    source=LeadSource.INSTAGRAM,
    source_external_id="IG_CROSS_CHANNEL_001",
    requirement="We need an AI chatbot for customer support.",
    preferred_channel="Instagram DM",
)

website_lead = LeadCreate(
    name="Cross Channel Test Prospect",
    email=email,
    source=LeadSource.WEBSITE,
    source_external_id="WEB_CROSS_CHANNEL_001",
    requirement="We need an AI chatbot for customer support.",
    preferred_channel="Email",
)

try:
    service = IngestionService(db)

    first = service.ingest_webhook_lead(
        provider="instagram",
        external_event_id="IG-CROSS-CHANNEL-EVENT-001",
        event_type="instagram.message_received",
        raw_payload={"test": "instagram"},
        lead_create=instagram_lead,
        external_conversation_id="ig-conv-cross-channel-001",
        run_sync_qualification=False,
    )
    db.commit()
    print("INSTAGRAM:", first)

    second = service.ingest_webhook_lead(
        provider="website",
        external_event_id="WEB-CROSS-CHANNEL-EVENT-001",
        event_type="website.form_submitted",
        raw_payload={"test": "website"},
        lead_create=website_lead,
        external_conversation_id="web-conv-cross-channel-001",
        run_sync_qualification=False,
    )
    db.commit()
    print("WEBSITE:", second)

except Exception:
    db.rollback()
    raise
finally:
    db.close()
