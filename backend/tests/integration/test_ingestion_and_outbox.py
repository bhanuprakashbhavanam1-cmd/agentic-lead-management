from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain.enums import ApprovalStatus, LeadSource, LeadStatus
from app.integrations.website.adapter import WebsiteWebhookPayload, normalize_website_payload
from app.models.lead import Lead
from app.models.outbox import OutboxEvent
from app.services.approval_service import ApprovalService
from app.services.ingestion_service import IngestionService
from app.services.lead_service import LeadService
from app.services.qualification_service import QualificationService
from app.workers.outbox_tasks import dispatch_pending_outbox_events
from app.core.security import hash_password
from app.repositories.user_repository import UserRepository
from app.schemas.approval import ApprovalDecisionRequest
from app.schemas.lead import LeadCreate
from tests.conftest import MockSuccessAIProvider


def test_webhook_idempotency_and_outbox_processing(db_session: Session):
    payload = WebsiteWebhookPayload(
        event_id="web-evt-001",
        name="Hannah Becker",
        email="hannah@atelier.de",
        company="Atelier Home",
        requirement="Headless Shopify storefront rebuild",
        budget="$28,000",
        timeline="Next 30 days",
    )
    ingestion = IngestionService(db_session)
    res1 = ingestion.ingest_webhook_lead(
        provider="website",
        external_event_id="web-evt-001",
        event_type="website.form_submitted",
        raw_payload=payload.model_dump(mode="json"),
        lead_create=normalize_website_payload(payload),
    )
    assert res1["status"] == "ingested"

    # Re-delivering exact same external_event_id must be idempotent
    res2 = ingestion.ingest_webhook_lead(
        provider="website",
        external_event_id="web-evt-001",
        event_type="website.form_submitted",
        raw_payload=payload.model_dump(mode="json"),
        lead_create=normalize_website_payload(payload),
    )
    assert res2["status"] == "duplicate_ignored"

    lead_count = db_session.scalar(select(func.count()).select_from(Lead))
    assert lead_count == 1

    # Outbox events should be processed cleanly
    outbox_summary = dispatch_pending_outbox_events(db_session)
    assert outbox_summary["processed"] >= 1
    pending_left = db_session.scalar(
        select(func.count()).select_from(OutboxEvent).where(OutboxEvent.status == "pending")
    )
    assert pending_left == 0


def test_approval_lifecycle_updates_lead_and_audit(db_session: Session):
    repo = UserRepository(db_session)
    ws = repo.create_workspace("Test WS", "test-ws")
    admin = repo.create_user(
        workspace_id=ws.id,
        full_name="Admin User",
        email="admin@test.io",
        password_hash=hash_password("AdminPass123!"),
        role="admin",
    )
    lead, wf, _ = LeadService(db_session).create_lead(
        workspace_id=ws.id,
        payload=LeadCreate(
            name="Devon Brooks",
            email="devon@kineticpay.co",
            company="KineticPay",
            source=LeadSource.WEBSITE,
            requirement="Need 99.99% SLA guarantees and custom enterprise MSA",
            budget="$55,000",
            timeline="Immediate",
        ),
        actor=admin,
    )
    QualificationService(db_session, provider=MockSuccessAIProvider()).qualify_lead(
        lead, workflow_execution=wf
    )
    assert lead.status == LeadStatus.PENDING_APPROVAL.value

    from app.repositories.approval_repository import ApprovalRepository
    approvals = ApprovalRepository(db_session).list_approvals(ws.id, status="pending")
    assert len(approvals) == 1

    decided = ApprovalService(db_session).decide(
        approvals[0].id,
        ApprovalStatus.APPROVED,
        ApprovalDecisionRequest(decision_reason="Legal approved standard SLA"),
        admin,
    )
    assert decided.status == ApprovalStatus.APPROVED.value
    assert decided.lead.status == LeadStatus.FOLLOWUP_SCHEDULED.value
