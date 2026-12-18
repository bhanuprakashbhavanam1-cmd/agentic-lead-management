"""Add scheduling appointments, slots, notifications, checkpoints, and message/approval metadata

Revision ID: 0002_scheduling
Revises: 0001_initial_schema
Create Date: 2026-12-18
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_scheduling"
down_revision: Union[str, None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

json_type = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.add_column("messages", sa.Column("subject", sa.String(255), nullable=True))
    op.add_column(
        "messages",
        sa.Column("metadata", json_type, nullable=False, server_default=sa.text("'{}'")),
    )

    op.add_column("approvals", sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "approvals",
        sa.Column("metadata", json_type, nullable=False, server_default=sa.text("'{}'")),
    )

    op.create_table(
        "appointments",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("workspace_id", sa.Uuid(), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("lead_id", sa.Uuid(), sa.ForeignKey("leads.id", ondelete="CASCADE"), nullable=False),
        sa.Column("conversation_id", sa.Uuid(), sa.ForeignKey("conversations.id", ondelete="SET NULL"), nullable=True),
        sa.Column("calendar_integration_id", sa.Uuid(), sa.ForeignKey("integrations.id", ondelete="SET NULL"), nullable=True),
        sa.Column("calendar_id", sa.String(255), nullable=True),
        sa.Column("calendar_event_id", sa.String(255), nullable=True),
        sa.Column("meeting_url", sa.Text(), nullable=True),
        sa.Column("title", sa.String(240), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("customer_email", sa.String(255), nullable=True),
        sa.Column("start_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("end_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("timezone", sa.String(80), nullable=False, server_default="UTC"),
        sa.Column("duration_minutes", sa.Integer(), nullable=False, server_default="30"),
        sa.Column("requested_date", sa.String(32), nullable=True),
        sa.Column("date_expression", sa.String(120), nullable=True),
        sa.Column("requested_start_time", sa.String(16), nullable=True),
        sa.Column("requested_end_time", sa.String(16), nullable=True),
        sa.Column("extraction_confidence", sa.Float(), nullable=False, server_default="0"),
        sa.Column("ai_explanation", sa.Text(), nullable=True),
        sa.Column("extracted_payload", json_type, nullable=False, server_default=sa.text("'{}'")),
        sa.Column("status", sa.String(48), nullable=False, server_default="requested"),
        sa.Column("booking_approval_id", sa.Uuid(), sa.ForeignKey("approvals.id", ondelete="SET NULL"), nullable=True),
        sa.Column("email_approval_id", sa.Uuid(), sa.ForeignKey("approvals.id", ondelete="SET NULL"), nullable=True),
        sa.Column("confirmation_message_id", sa.Uuid(), sa.ForeignKey("messages.id", ondelete="SET NULL"), nullable=True),
        sa.Column("rescheduled_from_id", sa.Uuid(), sa.ForeignKey("appointments.id", ondelete="SET NULL"), nullable=True),
        sa.Column("idempotency_key", sa.String(160), nullable=True),
        sa.Column("booking_request_id", sa.String(160), nullable=True),
        sa.Column("cancellation_reason", sa.Text(), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("created_by", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "idempotency_key", name="uq_appointment_workspace_idempotency"),
    )
    op.create_index("ix_appointments_workspace_id", "appointments", ["workspace_id"])
    op.create_index("ix_appointments_workspace_status", "appointments", ["workspace_id", "status"])
    op.create_index("ix_appointments_workspace_start", "appointments", ["workspace_id", "start_time"])
    op.create_index("ix_appointments_lead_id", "appointments", ["lead_id"])
    op.create_index("ix_appointments_conversation_id", "appointments", ["conversation_id"])

    op.create_table(
        "appointment_slots",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("workspace_id", sa.Uuid(), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("appointment_id", sa.Uuid(), sa.ForeignKey("appointments.id", ondelete="CASCADE"), nullable=False),
        sa.Column("start_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("end_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("timezone", sa.String(80), nullable=False),
        sa.Column("availability_status", sa.String(32), nullable=False, server_default="available"),
        sa.Column("selected", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_appointment_slots_workspace_id", "appointment_slots", ["workspace_id"])
    op.create_index("ix_appointment_slots_appointment", "appointment_slots", ["appointment_id"])
    op.create_index("ix_appointment_slots_window", "appointment_slots", ["workspace_id", "start_time", "end_time"])

    op.create_table(
        "notifications",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("workspace_id", sa.Uuid(), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("recipient_user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=True),
        sa.Column("notification_type", sa.String(64), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("related_lead_id", sa.Uuid(), sa.ForeignKey("leads.id", ondelete="SET NULL"), nullable=True),
        sa.Column("related_conversation_id", sa.Uuid(), sa.ForeignKey("conversations.id", ondelete="SET NULL"), nullable=True),
        sa.Column("related_appointment_id", sa.Uuid(), sa.ForeignKey("appointments.id", ondelete="SET NULL"), nullable=True),
        sa.Column("related_approval_id", sa.Uuid(), sa.ForeignKey("approvals.id", ondelete="SET NULL"), nullable=True),
        sa.Column("is_read", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_notifications_workspace_created", "notifications", ["workspace_id", "created_at"])
    op.create_index("ix_notifications_recipient_read", "notifications", ["workspace_id", "recipient_user_id", "is_read"])

    op.create_table(
        "langgraph_checkpoints",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("thread_id", sa.String(160), nullable=False),
        sa.Column("checkpoint_ns", sa.String(160), nullable=False, server_default=""),
        sa.Column("checkpoint_id", sa.String(160), nullable=False),
        sa.Column("parent_checkpoint_id", sa.String(160), nullable=True),
        sa.Column("type_name", sa.String(120), nullable=False),
        sa.Column("checkpoint_data", sa.Text(), nullable=False),
        sa.Column("metadata", json_type, nullable=False, server_default=sa.text("'{}'")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("thread_id", "checkpoint_ns", "checkpoint_id", name="uq_lg_checkpoint_key"),
    )
    op.create_index("ix_lg_checkpoints_thread", "langgraph_checkpoints", ["thread_id", "checkpoint_ns"])

    op.create_table(
        "langgraph_checkpoint_writes",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("thread_id", sa.String(160), nullable=False),
        sa.Column("checkpoint_ns", sa.String(160), nullable=False, server_default=""),
        sa.Column("checkpoint_id", sa.String(160), nullable=False),
        sa.Column("task_id", sa.String(160), nullable=False),
        sa.Column("idx", sa.Integer(), nullable=False),
        sa.Column("channel", sa.String(160), nullable=False),
        sa.Column("type_name", sa.String(120), nullable=False),
        sa.Column("value_data", sa.Text(), nullable=False),
        sa.Column("task_path", sa.String(255), nullable=False, server_default=""),
        sa.UniqueConstraint(
            "thread_id", "checkpoint_ns", "checkpoint_id", "task_id", "idx",
            name="uq_lg_checkpoint_write_key",
        ),
    )
    op.create_index("ix_lg_writes_lookup", "langgraph_checkpoint_writes", ["thread_id", "checkpoint_ns", "checkpoint_id"])


def downgrade() -> None:
    op.drop_table("langgraph_checkpoint_writes")
    op.drop_table("langgraph_checkpoints")
    op.drop_table("notifications")
    op.drop_table("appointment_slots")
    op.drop_table("appointments")
    op.drop_column("approvals", "metadata")
    op.drop_column("approvals", "expires_at")
    op.drop_column("messages", "metadata")
    op.drop_column("messages", "subject")
