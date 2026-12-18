"""
Optional local bootstrap script to create an initial admin user and sample records
in PostgreSQL for local development.
Usage: python -m scripts.seed_admin
"""
from app.core.security import hash_password
from app.database.session import SessionLocal
from app.domain.enums import LeadSource, UserRole
from app.models.integration import Integration, WorkspaceSettings
from app.repositories.user_repository import UserRepository
from app.schemas.lead import LeadCreate
from app.services.lead_service import LeadService
from app.services.notification_service import DEFAULT_WORKSPACE_SETTINGS
from app.services.qualification_service import QualificationService


def main() -> None:
    db = SessionLocal()
    try:
        repo = UserRepository(db)
        if repo.count_users() > 0:
            print("Database already initialized; skipping seed.")
            return

        ws = repo.create_workspace("LeadPilot Solutions", "leadpilot-solutions")
        db.add(WorkspaceSettings(workspace_id=ws.id, settings_json=DEFAULT_WORKSPACE_SETTINGS))
        for provider in ("instagram", "website", "google_calendar", "microsoft_teams"):
            db.add(
                Integration(
                    workspace_id=ws.id,
                    provider=provider,
                    connection_status="unconfigured",
                    configuration_metadata={},
                )
            )

        admin = repo.create_user(
            workspace_id=ws.id,
            full_name="Alex Rivera",
            email="alex.rivera@leadpilot.io",
            password_hash=hash_password("AdminPass123!"),
            role=UserRole.ADMIN.value,
            avatar_color="#7167F8",
        )
        manager = repo.create_user(
            workspace_id=ws.id,
            full_name="Priya Sharma",
            email="priya.sharma@leadpilot.io",
            password_hash=hash_password("ManagerPass123!"),
            role=UserRole.MANAGER.value,
            avatar_color="#16A37A",
        )

        lead_svc = LeadService(db)
        qual_svc = QualificationService(db)

        samples = [
            LeadCreate(
                name="Maya Lin",
                email="maya.lin@vervehealth.io",
                phone="+1 (415) 890-3321",
                company="Verve Health Systems",
                location="San Francisco, CA",
                source=LeadSource.WEBSITE,
                requirement="HIPAA-compliant patient intake portal and EHR FHIR API integration within 3 weeks.",
                budget="$45,000 - $65,000",
                timeline="Immediate (2-3 weeks)",
            ),
            LeadCreate(
                name="Liam O'Connor",
                email="liam@northstarfreight.com",
                phone="+1 (312) 644-8820",
                company="Northstar Freight Logistics",
                location="Chicago, IL",
                source=LeadSource.INSTAGRAM,
                requirement="Custom dispatch automation and live fleet tracking dashboard for 120 trucks.",
                budget="$35,000",
                timeline="This month",
            ),
            LeadCreate(
                name="Olivia Harper",
                email="olivia@harpermedia.ca",
                phone="+1 (416) 558-1904",
                company="Harper Digital Media",
                location="Toronto, Canada",
                source=LeadSource.INSTAGRAM,
                requirement="Exploring general ideas for a future analytics portal.",
                budget="Not specified",
                timeline="Just exploring",
            ),
        ]

        for idx, sample in enumerate(samples):
            owner = admin.id if idx % 2 == 0 else manager.id
            lead, wf, _ = lead_svc.create_lead(
                workspace_id=ws.id,
                payload=sample,
                actor=admin,
                owner_id=owner,
            )
            qual_svc.qualify_lead(lead, workflow_execution=wf)

        db.commit()
        print("Seeded admin (alex.rivera@leadpilot.io / AdminPass123!) and 3 initial leads.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
