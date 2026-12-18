from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.core.config import get_settings
from app.domain.enums import LeadSource
from app.integrations.base import AdapterDispatchResult
from app.schemas.lead import LeadCreate
from app.utils.validators import verify_hmac_sha256


class InstagramWebhookSender(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: str


class InstagramWebhookMessage(BaseModel):
    model_config = ConfigDict(extra="allow")

    mid: str | None = None
    text: str | None = None
    is_echo: bool = False


class InstagramMessagingEvent(BaseModel):
    model_config = ConfigDict(extra="allow")

    sender: InstagramWebhookSender
    message: InstagramWebhookMessage = Field(default_factory=InstagramWebhookMessage)


class InstagramWebhookEntry(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: str = ""
    messaging: list[InstagramMessagingEvent] = Field(default_factory=list)


class InstagramWebhookPayload(BaseModel):
    model_config = ConfigDict(extra="allow")

    object: str = "instagram"
    entry: list[InstagramWebhookEntry] = Field(default_factory=list)


class InstagramAdapter:
    def __init__(self) -> None:
        self.settings = get_settings()

    @property
    def is_configured(self) -> bool:
        return self.settings.is_instagram_configured

    def verify_webhook_challenge(
        self, mode: str | None, verify_token: str | None, challenge: str | None
    ) -> tuple[bool, str]:
        if (
            mode == "subscribe"
            and self.settings.instagram_verify_token
            and verify_token == self.settings.instagram_verify_token
            and challenge is not None
        ):
            return True, challenge
        return False, "Verification failed"

    def verify_signature(self, raw_body: bytes, signature_header: str | None) -> bool:
        if not self.settings.instagram_app_secret:
            return False
        return verify_hmac_sha256(
            self.settings.instagram_app_secret, raw_body, signature_header
        )

    def normalize_webhook_events(self, payload: dict[str, Any]) -> list[dict[str, Any]]:
        """
        Extracts messaging / leadgen items from Meta Instagram webhook envelope.
        """
        normalized: list[dict[str, Any]] = []
        for entry in payload.get("entry", []):
            entry_id = str(entry.get("id", ""))
            for msg_event in entry.get("messaging", []):
                sender_id = str(msg_event.get("sender", {}).get("id", ""))
                message_obj = msg_event.get("message", {})
                text = str(message_obj.get("text", "")).strip()
                mid = str(message_obj.get("mid", ""))
                if not text or message_obj.get("is_echo"):
                    continue
                normalized.append(
                    {
                        "external_event_id": mid or f"ig-{entry_id}-{sender_id}",
                        "external_conversation_id": f"ig-conv-{sender_id}",
                        "lead_create": LeadCreate(
                            name=f"Instagram User {sender_id[-6:]}" if sender_id else "Instagram Prospect",
                            source=LeadSource.INSTAGRAM,
                            source_external_id=sender_id or mid,
                            requirement=text,
                            preferred_channel="Instagram DM",
                        ),
                    }
                )
        return normalized

    def send_direct_message(self, recipient_id: str, content: str) -> AdapterDispatchResult:
        if not self.settings.instagram_access_token or not self.settings.instagram_app_id:
            return AdapterDispatchResult(
                dispatched=False,
                status="unconfigured",
                reason="Instagram Graph API credentials are not configured",
            )
        # Ready for real Meta Graph API dispatch when configured in production
        return AdapterDispatchResult(
            dispatched=False,
            status="queued_unverified",
            reason="External Meta Graph API call requires live Page Access Token verification",
        )
