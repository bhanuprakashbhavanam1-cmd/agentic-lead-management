import random
import time
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlencode

import httpx

from app.core.config import get_settings
from app.integrations.base import AdapterDispatchResult

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_REVOKE_URL = "https://oauth2.googleapis.com/revoke"
GOOGLE_CALENDAR_API_BASE = "https://www.googleapis.com/calendar/v3"

GOOGLE_CALENDAR_SCOPES = [
    "https://www.googleapis.com/auth/calendar.readonly",
    "https://www.googleapis.com/auth/calendar.events",
]


class CalendarAPIError(Exception):
    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        retryable: bool = False,
        requires_reauth: bool = False,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.retryable = retryable
        self.requires_reauth = requires_reauth


class GoogleCalendarAdapter:
    def __init__(self, http_client: httpx.Client | None = None) -> None:
        self.settings = get_settings()
        self._injected_client = http_client

    @property
    def is_configured(self) -> bool:
        return self.settings.is_google_calendar_configured

    def _request(
        self,
        method: str,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
        data_body: dict[str, Any] | None = None,
        max_attempts: int = 3,
    ) -> httpx.Response:
        last_exc: Exception | None = None
        for attempt in range(1, max_attempts + 1):
            try:
                if self._injected_client is not None:
                    resp = self._injected_client.request(
                        method,
                        url,
                        headers=headers,
                        params=params,
                        json=json_body,
                        data=data_body,
                        timeout=15.0,
                    )
                else:
                    with httpx.Client(timeout=15.0) as client:
                        resp = client.request(
                            method,
                            url,
                            headers=headers,
                            params=params,
                            json=json_body,
                            data=data_body,
                        )
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                last_exc = exc
                if attempt < max_attempts:
                    backoff = (0.4 * (2 ** (attempt - 1))) + random.uniform(0.05, 0.25)
                    time.sleep(backoff)
                    continue
                raise CalendarAPIError(
                    f"Google Calendar request timed out or failed to connect: {exc}",
                    retryable=True,
                ) from exc

            if resp.status_code in {429, 500, 502, 503, 504} and attempt < max_attempts:
                backoff = (0.5 * (2 ** (attempt - 1))) + random.uniform(0.05, 0.3)
                time.sleep(backoff)
                continue

            if resp.status_code == 401:
                raise CalendarAPIError(
                    "Google Calendar access token expired or was rejected (401)",
                    status_code=401,
                    requires_reauth=True,
                )
            if resp.status_code == 403:
                raise CalendarAPIError(
                    "Google Calendar API permission denied (403); verify Calendar API & scopes",
                    status_code=403,
                    requires_reauth=False,
                )
            if resp.status_code == 404:
                raise CalendarAPIError(
                    "Selected Google Calendar or event was not found (404)",
                    status_code=404,
                )
            if resp.status_code >= 400:
                detail = resp.text[:400]
                raise CalendarAPIError(
                    f"Google Calendar API error ({resp.status_code}): {detail}",
                    status_code=resp.status_code,
                    retryable=resp.status_code >= 500 or resp.status_code == 429,
                )
            return resp

        raise CalendarAPIError(f"Google Calendar request failed: {last_exc}", retryable=True)

    def build_authorization_url(self, state: str) -> str:
        if not self.is_configured:
            raise CalendarAPIError(
                "GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET are not configured",
                status_code=503,
            )
        params = {
            "client_id": self.settings.google_client_id,
            "redirect_uri": self.settings.google_redirect_uri,
            "response_type": "code",
            "scope": " ".join(GOOGLE_CALENDAR_SCOPES),
            "access_type": "offline",
            "prompt": "consent",
            "include_granted_scopes": "true",
            "state": state,
        }
        return f"{GOOGLE_AUTH_URL}?{urlencode(params)}"

    def exchange_code_for_tokens(self, code: str) -> dict[str, Any]:
        if not self.is_configured:
            raise CalendarAPIError("Google OAuth client credentials are not configured", status_code=503)
        resp = self._request(
            "POST",
            GOOGLE_TOKEN_URL,
            data_body={
                "code": code,
                "client_id": self.settings.google_client_id,
                "client_secret": self.settings.google_client_secret,
                "redirect_uri": self.settings.google_redirect_uri,
                "grant_type": "authorization_code",
            },
        )
        data = resp.json()
        if "access_token" not in data:
            raise CalendarAPIError("Google OAuth token response did not include access_token")
        return data

    def refresh_access_token(self, refresh_token: str) -> dict[str, Any]:
        if not self.is_configured:
            raise CalendarAPIError("Google OAuth client credentials are not configured", status_code=503)
        try:
            resp = self._request(
                "POST",
                GOOGLE_TOKEN_URL,
                data_body={
                    "refresh_token": refresh_token,
                    "client_id": self.settings.google_client_id,
                    "client_secret": self.settings.google_client_secret,
                    "grant_type": "refresh_token",
                },
            )
        except CalendarAPIError as exc:
            raise CalendarAPIError(
                f"Google OAuth refresh token invalid or revoked: {exc.message}",
                status_code=exc.status_code or 401,
                requires_reauth=True,
            ) from exc
        data = resp.json()
        if "access_token" not in data:
            raise CalendarAPIError(
                "Google OAuth refresh response did not include access_token",
                requires_reauth=True,
            )
        return data

    def revoke_token(self, token: str) -> bool:
        try:
            self._request("POST", GOOGLE_REVOKE_URL, data_body={"token": token}, max_attempts=1)
            return True
        except CalendarAPIError:
            return False

    def list_calendars(self, access_token: str) -> list[dict[str, Any]]:
        resp = self._request(
            "GET",
            f"{GOOGLE_CALENDAR_API_BASE}/users/me/calendarList",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        items = resp.json().get("items", [])
        return [
            {
                "id": item.get("id", ""),
                "summary": item.get("summary", item.get("id", "Calendar")),
                "time_zone": item.get("timeZone", "UTC"),
                "primary": bool(item.get("primary", False)),
                "access_role": item.get("accessRole", "reader"),
            }
            for item in items
            if item.get("id")
        ]

    def query_free_busy(
        self,
        access_token: str,
        *,
        calendar_id: str,
        time_min: datetime,
        time_max: datetime,
        timezone_name: str,
    ) -> list[tuple[datetime, datetime]]:
        payload = {
            "timeMin": time_min.astimezone(timezone.utc).isoformat().replace("+00:00", "Z"),
            "timeMax": time_max.astimezone(timezone.utc).isoformat().replace("+00:00", "Z"),
            "timeZone": timezone_name,
            "items": [{"id": calendar_id}],
        }
        resp = self._request(
            "POST",
            f"{GOOGLE_CALENDAR_API_BASE}/freeBusy",
            headers={"Authorization": f"Bearer {access_token}"},
            json_body=payload,
        )
        body = resp.json()
        calendars = body.get("calendars", {})
        cal_data = calendars.get(calendar_id)
        if cal_data is None and len(calendars) == 1:
            cal_data = next(iter(calendars.values()))
        if cal_data is None:
            raise CalendarAPIError(
                f"FreeBusy response omitted calendar '{calendar_id}'",
                retryable=True,
            )
        if cal_data.get("errors"):
            reasons = ", ".join(str(err.get("reason", "error")) for err in cal_data["errors"])
            raise CalendarAPIError(
                f"Google FreeBusy returned errors for calendar '{calendar_id}': {reasons}",
                status_code=404 if "notFound" in reasons else 502,
                retryable="notFound" not in reasons,
            )

        busy_intervals: list[tuple[datetime, datetime]] = []
        for slot in cal_data.get("busy", []):
            start_raw = slot.get("start")
            end_raw = slot.get("end")
            if not start_raw or not end_raw:
                continue
            s_dt = datetime.fromisoformat(start_raw.replace("Z", "+00:00"))
            e_dt = datetime.fromisoformat(end_raw.replace("Z", "+00:00"))
            busy_intervals.append((s_dt, e_dt))
        return busy_intervals

    def create_event_with_meet(
        self,
        access_token: str,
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
        payload: dict[str, Any] = {
            "summary": title,
            "description": description,
            "start": {
                "dateTime": start_time.isoformat(),
                "timeZone": timezone_name,
            },
            "end": {
                "dateTime": end_time.isoformat(),
                "timeZone": timezone_name,
            },
            "attendees": [{"email": email} for email in attendees if email],
            "conferenceData": {
                "createRequest": {
                    "requestId": request_id,
                    "conferenceSolutionKey": {"type": "hangoutsMeet"},
                }
            },
            "reminders": {"useDefault": True},
        }
        resp = self._request(
            "POST",
            f"{GOOGLE_CALENDAR_API_BASE}/calendars/{calendar_id}/events",
            headers={"Authorization": f"Bearer {access_token}"},
            params={"conferenceDataVersion": 1, "sendUpdates": "all"},
            json_body=payload,
        )
        return self._parse_event_response(resp.json())

    def get_event(
        self, access_token: str, *, calendar_id: str, event_id: str
    ) -> dict[str, Any] | None:
        try:
            resp = self._request(
                "GET",
                f"{GOOGLE_CALENDAR_API_BASE}/calendars/{calendar_id}/events/{event_id}",
                headers={"Authorization": f"Bearer {access_token}"},
            )
            return self._parse_event_response(resp.json())
        except CalendarAPIError as exc:
            if exc.status_code == 404:
                return None
            raise

    def delete_event(self, access_token: str, *, calendar_id: str, event_id: str) -> bool:
        try:
            self._request(
                "DELETE",
                f"{GOOGLE_CALENDAR_API_BASE}/calendars/{calendar_id}/events/{event_id}",
                headers={"Authorization": f"Bearer {access_token}"},
                params={"sendUpdates": "all"},
            )
            return True
        except CalendarAPIError as exc:
            if exc.status_code == 404:
                return True
            raise

    @staticmethod
    def _parse_event_response(data: dict[str, Any]) -> dict[str, Any]:
        meet_url = data.get("hangoutLink")
        conf = data.get("conferenceData") or {}
        create_status = (conf.get("createRequest") or {}).get("status", {}).get("statusCode")
        if not meet_url:
            for ep in conf.get("entryPoints", []):
                if ep.get("entryPointType") == "video" and ep.get("uri"):
                    meet_url = ep["uri"]
                    break
        return {
            "event_id": data.get("id"),
            "status": data.get("status", "confirmed"),
            "html_link": data.get("htmlLink"),
            "meeting_url": meet_url,
            "conference_status": create_status or ("success" if meet_url else "pending"),
            "raw": data,
        }

    def schedule_consultation(
        self, *, attendee_email: str | None, summary: str, start_time: datetime
    ) -> AdapterDispatchResult:
        if not self.is_configured:
            return AdapterDispatchResult(
                dispatched=False,
                status="unconfigured",
                reason="Google Calendar OAuth credentials are not configured; meeting not booked externally.",
            )
        if not attendee_email:
            return AdapterDispatchResult(
                dispatched=False,
                status="missing_attendee_email",
                reason="Lead has no email address for calendar invite.",
            )
        return AdapterDispatchResult(
            dispatched=False,
            status="pending_oauth_token",
            reason="Use the Appointment Scheduling Approval workflow to select an available slot and confirm booking.",
        )
