import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain.enums import ApprovalStatus, LeadCategory, LeadStatus
from app.models.approval import Approval
from app.models.integration import FollowUpTask
from app.models.lead import Lead
from app.models.user import User


class AnalyticsService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def overview(self, workspace_id: uuid.UUID) -> dict:
        total = int(
            self.db.scalar(
                select(func.count()).select_from(Lead).where(Lead.workspace_id == workspace_id)
            )
            or 0
        )
        hot = int(
            self.db.scalar(
                select(func.count())
                .select_from(Lead)
                .where(Lead.workspace_id == workspace_id, Lead.category == LeadCategory.HOT.value)
            )
            or 0
        )
        warm = int(
            self.db.scalar(
                select(func.count())
                .select_from(Lead)
                .where(Lead.workspace_id == workspace_id, Lead.category == LeadCategory.WARM.value)
            )
            or 0
        )
        cold = int(
            self.db.scalar(
                select(func.count())
                .select_from(Lead)
                .where(Lead.workspace_id == workspace_id, Lead.category == LeadCategory.COLD.value)
            )
            or 0
        )
        pending_approvals = int(
            self.db.scalar(
                select(func.count())
                .select_from(Approval)
                .where(
                    Approval.workspace_id == workspace_id,
                    Approval.status == ApprovalStatus.PENDING.value,
                )
            )
            or 0
        )
        converted = int(
            self.db.scalar(
                select(func.count())
                .select_from(Lead)
                .where(
                    Lead.workspace_id == workspace_id,
                    Lead.status == LeadStatus.CONVERTED.value,
                )
            )
            or 0
        )
        meetings = int(
            self.db.scalar(
                select(func.count())
                .select_from(Lead)
                .where(
                    Lead.workspace_id == workspace_id,
                    Lead.status.in_([LeadStatus.MEETING_BOOKED.value, LeadStatus.CONVERTED.value]),
                )
            )
            or 0
        )
        avg_conf = float(
            self.db.scalar(
                select(func.avg(Lead.confidence)).where(Lead.workspace_id == workspace_id)
            )
            or 0.0
        )
        conversion_rate = round((converted / total) * 100, 1) if total > 0 else 0.0
        lead_to_meeting_rate = round((meetings / total) * 100, 1) if total > 0 else 0.0
        meeting_to_customer_rate = round((converted / meetings) * 100, 1) if meetings > 0 else 0.0

        return {
            "total_leads": total,
            "hot_leads": hot,
            "warm_leads": warm,
            "cold_leads": cold,
            "pending_approvals": pending_approvals,
            "converted_leads": converted,
            "conversion_rate": conversion_rate,
            "lead_to_meeting_rate": lead_to_meeting_rate,
            "meeting_to_customer_rate": meeting_to_customer_rate,
            "mean_confidence": round(avg_conf * 100, 1),
        }

    def leads_over_time(self, workspace_id: uuid.UUID, days: int = 30) -> list[dict]:
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        leads = list(
            self.db.scalars(
                select(Lead)
                .where(Lead.workspace_id == workspace_id, Lead.created_at >= cutoff)
                .order_by(Lead.created_at.asc())
            )
        )
        buckets: dict[str, dict] = {}
        for lead in leads:
            day_key = lead.created_at.strftime("%b %d")
            if day_key not in buckets:
                buckets[day_key] = {"date": day_key, "instagram": 0, "website": 0, "total": 0}
            if lead.source == "Instagram":
                buckets[day_key]["instagram"] += 1
            else:
                buckets[day_key]["website"] += 1
            buckets[day_key]["total"] += 1
        return list(buckets.values())

    def source_performance(self, workspace_id: uuid.UUID) -> list[dict]:
        leads = list(self.db.scalars(select(Lead).where(Lead.workspace_id == workspace_id)))
        results = []
        for source in ("Website", "Instagram"):
            subset = [l for l in leads if l.source == source]
            total = len(subset)
            qualified = sum(
                1
                for l in subset
                if l.status not in {LeadStatus.NEW.value, LeadStatus.ARCHIVED.value}
            )
            converted = sum(1 for l in subset if l.status == LeadStatus.CONVERTED.value)
            avg_score = round(sum(l.score for l in subset) / total) if total > 0 else 0
            conv_rate = round((converted / total) * 100, 1) if total > 0 else 0.0
            results.append(
                {
                    "source": source,
                    "total_leads": total,
                    "qualified_leads": qualified,
                    "conversion_rate": conv_rate,
                    "avg_score": avg_score,
                }
            )
        return results

    def qualification_distribution(self, workspace_id: uuid.UUID) -> list[dict]:
        ov = self.overview(workspace_id)
        return [
            {"name": "Hot Leads", "value": ov["hot_leads"], "color": "#E45B65"},
            {"name": "Warm Leads", "value": ov["warm_leads"], "color": "#E9A23B"},
            {"name": "Cold Leads", "value": ov["cold_leads"], "color": "#5595E8"},
        ]

    def conversion_funnel(self, workspace_id: uuid.UUID) -> list[dict]:
        leads = list(self.db.scalars(select(Lead).where(Lead.workspace_id == workspace_id)))
        total = len(leads)
        qualified = sum(
            1
            for l in leads
            if l.status not in {LeadStatus.NEW.value, LeadStatus.ARCHIVED.value}
        )
        followups = sum(
            1
            for l in leads
            if l.status
            in {
                LeadStatus.FOLLOWUP_SCHEDULED.value,
                LeadStatus.MEETING_BOOKED.value,
                LeadStatus.CONVERTED.value,
            }
        )
        meetings = sum(
            1
            for l in leads
            if l.status in {LeadStatus.MEETING_BOOKED.value, LeadStatus.CONVERTED.value}
        )
        converted = sum(1 for l in leads if l.status == LeadStatus.CONVERTED.value)

        def pct(n: int) -> str:
            return f"{round((n / total) * 100, 1)}%" if total > 0 else "0%"

        return [
            {"stage": "New Leads", "count": total, "rate": pct(total), "fill": "#7167F8"},
            {"stage": "Qualified Leads", "count": qualified, "rate": pct(qualified), "fill": "#837AF9"},
            {"stage": "Follow-ups", "count": followups, "rate": pct(followups), "fill": "#9B93FA"},
            {"stage": "Meetings Booked", "count": meetings, "rate": pct(meetings), "fill": "#5595E8"},
            {"stage": "Converted Customers", "count": converted, "rate": pct(converted), "fill": "#16A37A"},
        ]

    def confidence_distribution(self, workspace_id: uuid.UUID) -> list[dict]:
        leads = list(self.db.scalars(select(Lead).where(Lead.workspace_id == workspace_id)))
        buckets = {
            "50-60%": 0,
            "60-70%": 0,
            "70-80%": 0,
            "80-90%": 0,
            "90-100%": 0,
        }
        for l in leads:
            pct = l.confidence * 100
            if pct < 60:
                buckets["50-60%"] += 1
            elif pct < 70:
                buckets["60-70%"] += 1
            elif pct < 80:
                buckets["70-80%"] += 1
            elif pct < 90:
                buckets["80-90%"] += 1
            else:
                buckets["90-100%"] += 1
        return [{"range": k, "count": v} for k, v in buckets.items()]

    def followup_performance(self, workspace_id: uuid.UUID) -> list[dict]:
        tasks = list(
            self.db.scalars(select(FollowUpTask).where(FollowUpTask.workspace_id == workspace_id))
        )
        groups = [
            ("consultation_booking", "Priority (Hot)"),
            ("personalized_followup", "Personalized (Warm)"),
            ("nurture_cadence", "Nurture (Cold)"),
        ]
        rows = []
        for task_type, label in groups:
            subset = [t for t in tasks if t.task_type == task_type]
            total = len(subset)
            completed = sum(1 for t in subset if t.status == "Completed")
            booked = sum(1 for t in subset if t.booking_confirmed)
            rows.append(
                {
                    "category": label,
                    "total_tasks": total,
                    "completed_rate": round((completed / total) * 100, 1) if total > 0 else 0,
                    "booking_rate": round((booked / total) * 100, 1) if total > 0 else 0,
                }
            )
        return rows

    def owner_performance(self, workspace_id: uuid.UUID) -> list[dict]:
        users = list(self.db.scalars(select(User).where(User.workspace_id == workspace_id)))
        leads = list(self.db.scalars(select(Lead).where(Lead.workspace_id == workspace_id)))
        rows = []
        for u in users:
            owned = [l for l in leads if l.owner_id == u.id]
            total = len(owned)
            converted = sum(1 for l in owned if l.status == LeadStatus.CONVERTED.value)
            rows.append(
                {
                    "name": u.full_name.split(" ")[0],
                    "full_name": u.full_name,
                    "assigned_leads": total,
                    "conversion_rate": round((converted / total) * 100, 1) if total > 0 else 0.0,
                }
            )
        return rows
