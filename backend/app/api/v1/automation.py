from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.dependencies import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.models.workflow import WorkflowExecution
from app.schemas.activity import WorkflowExecutionOut

router = APIRouter(prefix="/automation", tags=["Automation"])


@router.get("/summary")
def automation_summary(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    executions = list(
        db.scalars(
            select(WorkflowExecution)
            .where(WorkflowExecution.workspace_id == current_user.workspace_id)
            .order_by(WorkflowExecution.started_at.desc())
        )
    )
    total = len(executions)
    failed = sum(1 for e in executions if e.execution_status == "Failed")
    awaiting = sum(1 for e in executions if e.execution_status == "Awaiting Human Review")
    completed = sum(1 for e in executions if e.execution_status == "Completed")
    avg_ms = round(sum(e.duration_ms for e in executions) / total) if total > 0 else 0
    return {
        "workflow_name": "Native Lead Qualification Pipeline",
        "status": "Active",
        "total_executions": total,
        "successful_executions": completed + awaiting,
        "failed_executions": failed,
        "awaiting_review": awaiting,
        "avg_processing_ms": avg_ms,
        "last_execution_at": executions[0].started_at.isoformat() if executions else None,
    }


@router.get("/executions", response_model=list[WorkflowExecutionOut])
def list_executions(
    limit: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[WorkflowExecutionOut]:
    executions = list(
        db.scalars(
            select(WorkflowExecution)
            .options(joinedload(WorkflowExecution.lead))
            .where(WorkflowExecution.workspace_id == current_user.workspace_id)
            .order_by(WorkflowExecution.started_at.desc())
            .limit(limit)
        ).unique()
    )
    return [
        WorkflowExecutionOut(
            id=e.id,
            workspace_id=e.workspace_id,
            lead_id=e.lead_id,
            customer_name=e.lead.name if e.lead else None,
            source=e.lead.source if e.lead else None,
            workflow_name=e.workflow_name,
            execution_status=e.execution_status,
            routed_branch=e.routed_branch,
            duration_ms=e.duration_ms,
            summary=e.summary,
            started_at=e.started_at,
            completed_at=e.completed_at,
            error_message=e.error_message,
        )
        for e in executions
    ]


@router.get("/nodes")
def get_pipeline_nodes(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    executions = list(
        db.scalars(
            select(WorkflowExecution)
            .where(WorkflowExecution.workspace_id == current_user.workspace_id)
            .order_by(WorkflowExecution.started_at.desc())
            .limit(50)
        )
    )
    latest = executions[0] if executions else None
    last_ts = latest.started_at.isoformat() if latest else None
    avg_ms = round(sum(e.duration_ms for e in executions) / len(executions)) if executions else 0

    return [
        {
            "id": "node-source",
            "title": "Instagram / Website Lead",
            "subtitle": "Omnichannel Trigger",
            "stage": "ingest",
            "status": "healthy",
            "description": "Receives verified webhooks and API submissions from Website and Instagram adapters.",
            "last_execution": last_ts,
            "avg_duration_ms": 25,
            "total_count": len(executions),
        },
        {
            "id": "node-capture",
            "title": "Lead Capture",
            "subtitle": "Idempotency & Deduplication",
            "stage": "ingest",
            "status": "healthy",
            "description": "Enforces webhook idempotency and checks normalized email/phone duplicates.",
            "last_execution": last_ts,
            "avg_duration_ms": 45,
            "total_count": len(executions),
        },
        {
            "id": "node-normalize",
            "title": "Data Normalization",
            "subtitle": "LangGraph Input Sanitization",
            "stage": "process",
            "status": "healthy",
            "description": "Sanitizes untrusted customer text and normalizes contact attributes.",
            "last_execution": last_ts,
            "avg_duration_ms": 15,
            "total_count": len(executions),
        },
        {
            "id": "node-extract",
            "title": "AI Requirement Extraction",
            "subtitle": "Structured LLM Output",
            "stage": "ai",
            "status": "active",
            "description": "Extracts requirements, budget, timeline, and risk signals with Pydantic validation.",
            "last_execution": last_ts,
            "avg_duration_ms": avg_ms,
            "total_count": len(executions),
        },
        {
            "id": "node-qualify",
            "title": "Lead Qualification",
            "subtitle": "Schema Validation & Guardrails",
            "stage": "ai",
            "status": "active",
            "description": "Validates structured output, performs bounded repair if needed, and checks policy flags.",
            "last_execution": last_ts,
            "avg_duration_ms": 30,
            "total_count": len(executions),
        },
        {
            "id": "node-score",
            "title": "Lead Scoring",
            "subtitle": "Deterministic Business Engine",
            "stage": "ai",
            "status": "healthy",
            "description": "Computes weighted 0-100 score using configurable workspace scoring weights.",
            "last_execution": last_ts,
            "avg_duration_ms": 12,
            "total_count": len(executions),
        },
        {
            "id": "node-route",
            "title": "Decision Routing",
            "subtitle": "Deterministic Policy Router",
            "stage": "route",
            "status": "healthy",
            "description": "Routes leads to Hot, Warm, Cold, or Human Review tracks.",
            "last_execution": last_ts,
            "avg_duration_ms": 10,
            "total_count": len(executions),
        },
        {
            "id": "node-hot",
            "title": "Hot Lead",
            "subtitle": "Priority Follow-up & Booking",
            "stage": "outcome",
            "status": "healthy",
            "description": "Creates priority consultation follow-up task.",
            "last_execution": last_ts,
            "avg_duration_ms": 15,
            "total_count": sum(1 for e in executions if e.routed_branch == "Hot Lead"),
        },
        {
            "id": "node-warm",
            "title": "Warm Lead",
            "subtitle": "Personalized Follow-up",
            "stage": "outcome",
            "status": "healthy",
            "description": "Schedules personalized follow-up and discovery outreach.",
            "last_execution": last_ts,
            "avg_duration_ms": 15,
            "total_count": sum(1 for e in executions if e.routed_branch == "Warm Lead"),
        },
        {
            "id": "node-cold",
            "title": "Cold Lead",
            "subtitle": "Nurture Recommendation",
            "stage": "outcome",
            "status": "healthy",
            "description": "Assigns lead to long-term educational nurture cadence.",
            "last_execution": last_ts,
            "avg_duration_ms": 15,
            "total_count": sum(1 for e in executions if e.routed_branch == "Cold Lead"),
        },
        {
            "id": "node-approval",
            "title": "Human Review Required",
            "subtitle": "Approval Center Gate",
            "stage": "outcome",
            "status": "attention" if any(e.routed_branch == "Human Review" for e in executions) else "healthy",
            "description": "Pauses outbound automation and creates an Approval Center ticket.",
            "last_execution": last_ts,
            "avg_duration_ms": 20,
            "total_count": sum(1 for e in executions if e.routed_branch == "Human Review"),
        },
    ]
