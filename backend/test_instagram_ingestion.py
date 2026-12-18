
from app.database.session import SessionLocal
from app.schemas.lead import LeadCreate
from app.domain.enums import LeadSource
from app.services.ingestion_service import IngestionService

event_id = "IG-ASSESSMENT-IDEMPOTENCY-001"

payload = {
    "object": "instagram",
    "entry": [{
        "id": "IG_BUSINESS_TEST",
        "messaging": [{
            "sender": {"id": "IG_USER_TEST_001"},
            "message": {
                "mid": event_id,
                "text": (
                    "We need an AI chatbot for our business. "
                    "Budget is $12000 and we want to launch in two months."
                ),
                "is_echo": False
            }
        }]
    }]
}

lead_create = LeadCreate(
    name="Instagram Assessment Prospect",
    source=LeadSource.INSTAGRAM,
    source_external_id="IG_USER_TEST_001",
    requirement=(
        "We need an AI chatbot for our business. "
        "Budget is $12000 and we want to launch in two months."
    ),
    preferred_channel="Instagram DM"
)

db = SessionLocal()

try:
    service = IngestionService(db)

    first = service.ingest_webhook_lead(
        provider="instagram",
        external_event_id=event_id,
        event_type="instagram.message_received",
        raw_payload=payload,
        lead_create=lead_create,
        external_conversation_id="ig-conv-IG_USER_TEST_001",
        run_sync_qualification=False,
    )
    db.commit()
    print("FIRST REQUEST:", first)

    second = service.ingest_webhook_lead(
        provider="instagram",
        external_event_id=event_id,
        event_type="instagram.message_received",
        raw_payload=payload,
        lead_create=lead_create,
        external_conversation_id="ig-conv-IG_USER_TEST_001",
        run_sync_qualification=False,
    )
    db.commit()
    print("SECOND REQUEST:", second)

except Exception:
    db.rollback()
    raise
finally:
    db.close()
