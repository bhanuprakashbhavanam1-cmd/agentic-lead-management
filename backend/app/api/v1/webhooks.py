import hashlib
import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.session import get_db
from app.domain.enums import LeadSource
from app.integrations.instagram.adapter import InstagramAdapter, InstagramWebhookPayload
from app.integrations.website.adapter import (
    WebsiteWebhookPayload,
    normalize_website_payload,
)
from app.models.conversation import Conversation
from app.models.lead import Lead
from app.models.message import Message
from app.repositories.user_repository import UserRepository
from app.schemas.lead import LeadCreate
from app.schemas.scheduling import InboundMessageWebhookPayload
from app.services.ingestion_service import IngestionService
from app.services.scheduling_workflow_service import SchedulingWorkflowService
from app.utils.idempotency import record_webhook_event_if_new
from app.utils.validators import normalize_email

router = APIRouter(prefix="/webhooks", tags=["Webhooks"])


@router.post("/website", status_code=status.HTTP_202_ACCEPTED)
def website_webhook(
    payload: WebsiteWebhookPayload,
    x_website_secret: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> dict:
    settings = get_settings()
    if not settings.website_webhook_secret:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Website webhook secret is not configured",
        )
    if x_website_secret != settings.website_webhook_secret:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid website webhook secret",
        )

    event_id = payload.event_id or hashlib.sha256(
        json.dumps(payload.model_dump(mode="json"), sort_keys=True).encode("utf-8")
    ).hexdigest()
    lead_create = normalize_website_payload(payload)
    result = IngestionService(db).ingest_webhook_lead(
        provider="website",
        external_event_id=event_id,
        event_type="website.form_submitted",
        raw_payload=payload.model_dump(mode="json"),
        lead_create=lead_create,
    )
    db.commit()
    return result


@router.get("/instagram")
def instagram_webhook_verify(
    hub_mode: str | None = Query(default=None, alias="hub.mode"),
    hub_verify_token: str | None = Query(default=None, alias="hub.verify_token"),
    hub_challenge: str | None = Query(default=None, alias="hub.challenge"),
) -> Response:
    adapter = InstagramAdapter()
    ok, result = adapter.verify_webhook_challenge(
        hub_mode, hub_verify_token, hub_challenge
    )
    if not ok:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=result)
    return Response(content=result, media_type="text/plain")


@router.post("/instagram", status_code=status.HTTP_202_ACCEPTED)
async def instagram_webhook_receive(
    payload: InstagramWebhookPayload,
    request: Request,
    x_hub_signature_256: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> dict:
    adapter = InstagramAdapter()
    if not adapter.is_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Instagram integration is not configured with Meta credentials",
        )

    raw_body = await request.body()
    if not adapter.verify_signature(raw_body, x_hub_signature_256):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid X-Hub-Signature-256 header",
        )

    payload_dict = payload.model_dump(mode="json")
    events = adapter.normalize_webhook_events(payload_dict)
    results = []
    ingestion = IngestionService(db)
    for item in events:
        res = ingestion.ingest_webhook_lead(
            provider="instagram",
            external_event_id=item["external_event_id"],
            event_type="instagram.message_received",
            raw_payload=payload_dict,
            lead_create=item["lead_create"],
            external_conversation_id=item["external_conversation_id"],
        )
        results.append(res)
    db.commit()
    return {"processed_events": len(results), "results": results}


@router.post("/inbound-message", status_code=status.HTTP_202_ACCEPTED)
def inbound_message_webhook(
    payload: InboundMessageWebhookPayload,
    x_website_secret: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> dict:
    settings = get_settings()
    if payload.provider in {"website", "website_chat"}:
        if not settings.website_webhook_secret:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Website webhook secret is not configured",
            )
        if x_website_secret != settings.website_webhook_secret:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid website webhook secret",
            )

    ws = UserRepository(db).get_default_workspace()
    if ws is None:
        ws = UserRepository(db).create_workspace("LeadPilot Workspace", "leadpilot-workspace")

    event_id = payload.external_event_id or hashlib.sha256(
        json.dumps(payload.model_dump(mode="json"), sort_keys=True).encode("utf-8")
    ).hexdigest()
    webhook_event, is_new = record_webhook_event_if_new(
        db,
        provider=payload.provider,
        external_event_id=event_id,
        event_type=f"{payload.provider}.message_received",
        payload=payload.model_dump(mode="json"),
        workspace_id=ws.id,
    )
    if not is_new:
        return {"status": "duplicate_ignored", "webhook_event_id": str(webhook_event.id)}

    conv: Conversation | None = None
    if payload.conversation_id:
        conv = db.scalar(
            select(Conversation).where(
                Conversation.id == payload.conversation_id,
                Conversation.workspace_id == ws.id,
            )
        )
    if conv is None and payload.lead_id:
        conv = db.scalar(
            select(Conversation).where(
                Conversation.lead_id == payload.lead_id,
                Conversation.workspace_id == ws.id,
            )
        )
    if conv is None and payload.sender_email:
        norm_email = normalize_email(str(payload.sender_email))
        lead = db.scalar(
            select(Lead).where(
                Lead.workspace_id == ws.id,
                Lead.normalized_email == norm_email,
            )
        )
        if lead:
            conv = db.scalar(
                select(Conversation).where(
                    Conversation.lead_id == lead.id,
                    Conversation.workspace_id == ws.id,
                )
            )

    if conv is None:
        source = LeadSource.INSTAGRAM if payload.provider == "instagram" else LeadSource.WEBSITE
        res = IngestionService(db).ingest_webhook_lead(
            provider=payload.provider,
            external_event_id=f"{event_id}-lead",
            event_type=f"{payload.provider}.lead_created",
            raw_payload=payload.model_dump(mode="json"),
            lead_create=LeadCreate(
                name=payload.sender_name or "Inbound Prospect",
                email=payload.sender_email,
                source=source,
                requirement=payload.content,
            ),
        )
        webhook_event.processing_status = "processed"
        webhook_event.processed_at = datetime.now(timezone.utc)
        db.commit()
        return res

    now = datetime.now(timezone.utc)
    msg = Message(
        workspace_id=ws.id,
        conversation_id=conv.id,
        sender_type="customer",
        sender_name=payload.sender_name or (conv.lead.name if conv.lead else "Customer"),
        subject=payload.subject,
        content=payload.content,
        delivery_status="received",
        is_ai_generated=False,
        created_at=now,
    )
    db.add(msg)
    conv.unread_count += 1
    conv.updated_at = now
    webhook_event.processing_status = "processed"
    webhook_event.processed_at = now
    db.flush()

    scheduling = SchedulingWorkflowService(db).process_customer_message(
        conversation=conv,
        message_text=payload.content,
        sender_email=str(payload.sender_email) if payload.sender_email else None,
    )
    db.commit()
    return {
        "status": "processed",
        "webhook_event_id": str(webhook_event.id),
        "conversation_id": str(conv.id),
        "message_id": str(msg.id),
        "scheduling": scheduling,
    }
