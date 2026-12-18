from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.dependencies import get_current_user, require_roles
from app.database.session import get_db
from app.domain.enums import UserRole
from app.models.integration import WorkspaceSettings
from app.models.user import User
from app.schemas.settings import WorkspaceSettingsUpdate
from app.services.notification_service import (
    DEFAULT_WORKSPACE_SETTINGS,
    get_workspace_settings,
    record_audit_log,
)

router = APIRouter(prefix="/settings", tags=["Settings"])


def _integration_statuses() -> dict[str, Any]:
    cfg = get_settings()
    return {
        "instagram": {
            "configured": cfg.is_instagram_configured,
            "status": "configured" if cfg.is_instagram_configured else "unconfigured",
            "label": "Instagram Graph API",
        },
        "website": {
            "configured": cfg.is_website_webhook_configured,
            "status": "configured" if cfg.is_website_webhook_configured else "unconfigured",
            "label": "Website Webhook",
        },
        "google_calendar": {
            "configured": cfg.is_google_calendar_configured,
            "status": "configured" if cfg.is_google_calendar_configured else "unconfigured",
            "label": "Google Calendar OAuth",
        },
        "email": {
            "configured": cfg.is_email_configured,
            "provider": cfg.email_provider,
            "status": "configured" if cfg.is_email_configured else "unconfigured",
            "label": f"Email ({cfg.email_provider.upper()})" if cfg.email_provider != "none" else "Email Provider",
        },
        "microsoft_teams": {
            "configured": cfg.is_microsoft_teams_configured,
            "status": "configured" if cfg.is_microsoft_teams_configured else "unconfigured",
            "label": "Microsoft Teams",
        },
        "ai_provider": {
            "provider": cfg.ai_provider,
            "model": cfg.gemini_model if cfg.ai_provider == "gemini" else cfg.openai_model,
            "project_id": cfg.gemini_project_id if cfg.ai_provider == "gemini" else None,
            "configured": bool(
                (cfg.ai_provider == "openai" and cfg.openai_api_key)
                or (cfg.ai_provider == "gemini" and cfg.gemini_api_key)
            ),
            "status": (
                "configured"
                if (
                    (cfg.ai_provider == "openai" and cfg.openai_api_key)
                    or (cfg.ai_provider == "gemini" and cfg.gemini_api_key)
                )
                else "unconfigured"
            ),
            "label": "Google Gemini" if cfg.ai_provider == "gemini" else "OpenAI",
        },
    }


@router.get("")
def get_settings_endpoint(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    data = get_workspace_settings(db, current_user.workspace_id)
    return {
        **data,
        "integrations": _integration_statuses(),
    }


@router.patch("")
def update_settings_endpoint(
    payload: WorkspaceSettingsUpdate,
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.MANAGER)),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    record = db.scalar(
        select(WorkspaceSettings).where(
            WorkspaceSettings.workspace_id == current_user.workspace_id
        )
    )
    filtered_patch = payload.model_dump(exclude_none=True, exclude_unset=True)

    if record is None:
        merged = {**DEFAULT_WORKSPACE_SETTINGS}
        for k, v in filtered_patch.items():
            merged[k] = {**merged.get(k, {}), **v}
        record = WorkspaceSettings(
            workspace_id=current_user.workspace_id,
            settings_json=merged,
        )
        db.add(record)
    else:
        updated = {**record.settings_json}
        for k, v in filtered_patch.items():
            updated[k] = {**updated.get(k, {}), **v}
        record.settings_json = updated

    record_audit_log(
        db,
        workspace_id=current_user.workspace_id,
        actor_id=current_user.id,
        actor_label=current_user.full_name,
        action="settings_updated",
        entity_type="workspace_settings",
        entity_id=str(current_user.workspace_id),
        new_value={"sections": list(filtered_patch.keys())},
    )
    db.commit()
    return {
        **record.settings_json,
        "integrations": _integration_statuses(),
    }
