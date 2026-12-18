from app.core.config import get_settings
from app.integrations.base import AdapterDispatchResult


class MicrosoftTeamsAdapter:
    def __init__(self) -> None:
        self.settings = get_settings()

    @property
    def is_configured(self) -> bool:
        return self.settings.is_microsoft_teams_configured

    def send_channel_alert(self, title: str, message: str) -> AdapterDispatchResult:
        if not self.is_configured:
            return AdapterDispatchResult(
                dispatched=False,
                status="unconfigured",
                reason="Microsoft Teams credentials are not configured",
            )
        return AdapterDispatchResult(
            dispatched=False,
            status="pending_webhook_url",
            reason="Microsoft Teams client configured; channel webhook URL required.",
        )
