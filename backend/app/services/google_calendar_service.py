import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import AppException
from app.core.security import decrypt_secret, encrypt_secret
from app.domain.enums import NotificationType
from app.integrations.calendar.adapter import CalendarAPIError, GoogleCalendarAdapter
from app.models.integration import Integration
from app.models.user import User
from app.services.notification_service import (
    create_notification,
    get_workspace_settings,
    record_audit_log,
)


class GoogleCalendarService:
    def __init__(self, db: Session, adapter: GoogleCalendarAdapter | None = None) -> None:
        self.db = db
        self.adapter = adapter or GoogleCalendarAdapter()
        self.settings = get_settings()

    def _get_or_create_integration(self, workspace_id: uuid.UUID) -> Integration:
        integration = self.db.scalar(
            select(Integration).where(
                Integration.workspace_id == workspace_id,
                Integration.provider == "google_calendar",
            )
        )
        if integration is None:
            integration = Integration(
                workspace_id=workspace_id,
                provider="google_calendar",
                connection_status="unconfigured",
                configuration_metadata={},
            )
            self.db.add(integration)
            self.db.flush()
        return integration

    def create_oauth_connect_url(self, user: User) -> tuple[str, str]:
        if not self.adapter.is_configured:
            raise AppException(
                message="Google Calendar OAuth client credentials (GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET) are not configured on the server.",
                status_code=503,
                code="google_calendar_unconfigured",
            )
        now = datetime.now(timezone.utc)
        state = jwt.encode(
            {
                "workspace_id": str(user.workspace_id),
                "user_id": str(user.id),
                "purpose": "google_calendar_oauth",
                "nonce": str(uuid.uuid4()),
                "iat": int(now.timestamp()),
                "exp": int((now + timedelta(minutes=15)).timestamp()),
            },
            self.settings.jwt_secret_key,
            algorithm=self.settings.jwt_algorithm,
        )
        url = self.adapter.build_authorization_url(state)
        return url, state

    def handle_oauth_callback(self, *, code: str, state: str) -> Integration:
        try:
            decoded = jwt.decode(
                state,
                self.settings.jwt_secret_key,
                algorithms=[self.settings.jwt_algorithm],
            )
            if decoded.get("purpose") != "google_calendar_oauth":
                raise ValueError("Invalid state purpose")
            workspace_id = uuid.UUID(str(decoded["workspace_id"]))
            user_id = uuid.UUID(str(decoded["user_id"]))
        except (jwt.PyJWTError, ValueError, KeyError) as exc:
            raise AppException(
                message="Invalid or expired Google OAuth state parameter",
                status_code=400,
                code="invalid_oauth_state",
            ) from exc

        try:
            token_data = self.adapter.exchange_code_for_tokens(code)
        except CalendarAPIError as exc:
            raise AppException(
                message=exc.message,
                status_code=exc.status_code or 502,
                code="google_oauth_exchange_failed",
            ) from exc

        integration = self._get_or_create_integration(workspace_id)
        meta = dict(integration.configuration_metadata or {})
        access_token = token_data["access_token"]
        refresh_token = token_data.get("refresh_token")
        expires_in = int(token_data.get("expires_in", 3600))
        expires_at = datetime.now(timezone.utc) + timedelta(seconds=expires_in)

        meta["access_token_enc"] = encrypt_secret(access_token)
        if refresh_token:
            meta["refresh_token_enc"] = encrypt_secret(refresh_token)
        meta["token_expires_at"] = expires_at.isoformat()
        meta["scope"] = token_data.get("scope", "")
        meta["requires_reauth"] = False
        meta["last_error"] = None

        # Fetch calendars immediately to determine default primary calendar & timezone
        try:
            calendars = self.adapter.list_calendars(access_token)
            primary = next((c for c in calendars if c.get("primary")), calendars[0] if calendars else None)
            if primary:
                meta.setdefault("selected_calendar_id", primary["id"])
                meta.setdefault("selected_calendar_name", primary["summary"])
                meta["connected_email"] = primary["id"] if "@" in primary["id"] else meta.get("connected_email")
        except CalendarAPIError:
            pass

        integration.configuration_metadata = meta
        integration.connection_status = "connected"

        record_audit_log(
            self.db,
            workspace_id=workspace_id,
            actor_id=user_id,
            actor_label="OAuth Callback",
            action="google_calendar_connected",
            entity_type="integration",
            entity_id=str(integration.id),
            new_value={
                "connection_status": "connected",
                "selected_calendar_id": meta.get("selected_calendar_id"),
            },
        )
        self.db.flush()
        return integration

    def get_status(self, workspace_id: uuid.UUID) -> dict[str, Any]:
        integration = self._get_or_create_integration(workspace_id)
        meta = integration.configuration_metadata or {}
        ws_settings = get_workspace_settings(self.db, workspace_id)
        sched = ws_settings.get("scheduling", {})

        expires_raw = meta.get("token_expires_at")
        expires_dt = None
        if isinstance(expires_raw, str):
            try:
                expires_dt = datetime.fromisoformat(expires_raw)
            except ValueError:
                expires_dt = None

        has_tokens = bool(meta.get("access_token_enc") or meta.get("refresh_token_enc"))
        connected = integration.connection_status == "connected" and has_tokens and not bool(
            meta.get("requires_reauth")
        )
        return {
            "oauth_configured": self.adapter.is_configured,
            "connected": connected,
            "connection_status": integration.connection_status,
            "connected_email": meta.get("connected_email"),
            "selected_calendar_id": sched.get("selectedCalendarId") or meta.get("selected_calendar_id"),
            "selected_calendar_name": sched.get("selectedCalendarName") or meta.get("selected_calendar_name"),
            "token_expires_at": expires_dt,
            "requires_reauth": bool(meta.get("requires_reauth", False)),
            "last_error": meta.get("last_error"),
        }

    def _get_valid_access_token(self, workspace_id: uuid.UUID) -> tuple[str, Integration]:
        integration = self._get_or_create_integration(workspace_id)
        meta = dict(integration.configuration_metadata or {})
        access_enc = meta.get("access_token_enc")
        refresh_enc = meta.get("refresh_token_enc")

        if integration.connection_status != "connected" and not access_enc:
            raise AppException(
                message="Google Calendar is not connected for this workspace.",
                status_code=400,
                code="google_calendar_not_connected",
            )

        now = datetime.now(timezone.utc)
        expires_raw = meta.get("token_expires_at")
        is_expired = True
        if isinstance(expires_raw, str):
            try:
                is_expired = datetime.fromisoformat(expires_raw) <= (now + timedelta(seconds=120))
            except ValueError:
                is_expired = True

        if access_enc and not is_expired:
            try:
                return decrypt_secret(access_enc), integration
            except ValueError:
                pass

        if not refresh_enc:
            self._mark_requires_reauth(
                integration, "Google Calendar session expired and no refresh token is stored."
            )
            raise AppException(
                message="Google Calendar requires reconnection.",
                status_code=401,
                code="google_calendar_reauth_required",
            )

        try:
            refresh_token = decrypt_secret(refresh_enc)
            refreshed = self.adapter.refresh_access_token(refresh_token)
        except (ValueError, CalendarAPIError) as exc:
            msg = getattr(exc, "message", str(exc))
            self._mark_requires_reauth(integration, msg)
            raise AppException(
                message=f"Google Calendar token refresh failed; please reconnect: {msg}",
                status_code=401,
                code="google_calendar_reauth_required",
            ) from exc

        new_access = refreshed["access_token"]
        expires_in = int(refreshed.get("expires_in", 3600))
        meta["access_token_enc"] = encrypt_secret(new_access)
        meta["token_expires_at"] = (now + timedelta(seconds=expires_in)).isoformat()
        meta["requires_reauth"] = False
        meta["last_error"] = None
        integration.configuration_metadata = meta
        integration.connection_status = "connected"
        self.db.flush()
        return new_access, integration

    def _mark_requires_reauth(self, integration: Integration, reason: str) -> None:
        meta = dict(integration.configuration_metadata or {})
        meta["requires_reauth"] = True
        meta["last_error"] = reason
        integration.configuration_metadata = meta
        integration.connection_status = "requires_reauth"
        create_notification(
            self.db,
            workspace_id=integration.workspace_id,
            notification_type=NotificationType.APPOINTMENT_BOOKING_FAILED.value,
            title="Google Calendar Reconnection Required",
            description=reason,
        )
        self.db.flush()

    def list_calendars(self, workspace_id: uuid.UUID) -> list[dict[str, Any]]:
        access_token, integration = self._get_valid_access_token(workspace_id)
        try:
            return self.adapter.list_calendars(access_token)
        except CalendarAPIError as exc:
            if exc.requires_reauth:
                self._mark_requires_reauth(integration, exc.message)
            raise AppException(
                message=exc.message,
                status_code=exc.status_code or 502,
                code="google_calendar_error",
            ) from exc

    def select_calendar(
        self, workspace_id: uuid.UUID, calendar_id: str, calendar_name: str | None, actor: User
    ) -> dict[str, Any]:
        integration = self._get_or_create_integration(workspace_id)
        meta = dict(integration.configuration_metadata or {})
        meta["selected_calendar_id"] = calendar_id
        if calendar_name:
            meta["selected_calendar_name"] = calendar_name
        integration.configuration_metadata = meta
        record_audit_log(
            self.db,
            workspace_id=workspace_id,
            actor_id=actor.id,
            actor_label=actor.full_name,
            action="google_calendar_selected",
            entity_type="integration",
            entity_id=str(integration.id),
            new_value={"selected_calendar_id": calendar_id, "selected_calendar_name": calendar_name},
        )
        self.db.flush()
        return self.get_status(workspace_id)

    def disconnect(self, workspace_id: uuid.UUID, actor: User) -> dict[str, Any]:
        integration = self._get_or_create_integration(workspace_id)
        meta = dict(integration.configuration_metadata or {})
        for key in ("refresh_token_enc", "access_token_enc"):
            enc = meta.get(key)
            if enc:
                try:
                    self.adapter.revoke_token(decrypt_secret(enc))
                except ValueError:
                    pass
        integration.configuration_metadata = {}
        integration.connection_status = "unconfigured"
        record_audit_log(
            self.db,
            workspace_id=workspace_id,
            actor_id=actor.id,
            actor_label=actor.full_name,
            action="google_calendar_disconnected",
            entity_type="integration",
            entity_id=str(integration.id),
        )
        self.db.flush()
        return self.get_status(workspace_id)

    def resolve_calendar_id(self, workspace_id: uuid.UUID) -> str:
        ws_settings = get_workspace_settings(self.db, workspace_id)
        sched = ws_settings.get("scheduling", {})
        integration = self._get_or_create_integration(workspace_id)
        meta = integration.configuration_metadata or {}
        cal_id = sched.get("selectedCalendarId") or meta.get("selected_calendar_id") or "primary"
        return str(cal_id)

    def check_free_busy(
        self,
        workspace_id: uuid.UUID,
        *,
        time_min: datetime,
        time_max: datetime,
        timezone_name: str,
        calendar_id: str | None = None,
    ) -> tuple[list[tuple[datetime, datetime]], str, uuid.UUID]:
        access_token, integration = self._get_valid_access_token(workspace_id)
        cal_id = calendar_id or self.resolve_calendar_id(workspace_id)
        try:
            busy = self.adapter.query_free_busy(
                access_token,
                calendar_id=cal_id,
                time_min=time_min,
                time_max=time_max,
                timezone_name=timezone_name,
            )
            return busy, cal_id, integration.id
        except CalendarAPIError as exc:
            if exc.requires_reauth:
                self._mark_requires_reauth(integration, exc.message)
            elif exc.status_code == 404:
                create_notification(
                    self.db,
                    workspace_id=workspace_id,
                    notification_type=NotificationType.APPOINTMENT_BOOKING_FAILED.value,
                    title="Google Calendar Not Accessible",
                    description=exc.message,
                )
            raise

    def create_event_with_meet(
        self,
        workspace_id: uuid.UUID,
        *,
        calendar_id: str,
        title: str,
        description: str,
        start_time: datetime,
        end_time: datetime,
        timezone_name: str,
        attendees: list[str],
        request_id: str,
    ) -> dict[str, Any]:
        access_token, integration = self._get_valid_access_token(workspace_id)
        try:
            return self.adapter.create_event_with_meet(
                access_token,
                calendar_id=calendar_id,
                title=title,
                description=description,
                start_time=start_time,
                end_time=end_time,
                timezone_name=timezone_name,
                attendees=attendees,
                request_id=request_id,
            )
        except CalendarAPIError as exc:
            if exc.requires_reauth:
                self._mark_requires_reauth(integration, exc.message)
            raise

    def get_event(
        self, workspace_id: uuid.UUID, *, calendar_id: str, event_id: str
    ) -> dict[str, Any] | None:
        access_token, _ = self._get_valid_access_token(workspace_id)
        return self.adapter.get_event(access_token, calendar_id=calendar_id, event_id=event_id)

    def delete_event(self, workspace_id: uuid.UUID, *, calendar_id: str, event_id: str) -> bool:
        access_token, _ = self._get_valid_access_token(workspace_id)
        return self.adapter.delete_event(access_token, calendar_id=calendar_id, event_id=event_id)
