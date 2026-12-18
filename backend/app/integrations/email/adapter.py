import re
import smtplib
from email.message import EmailMessage
from email.utils import formataddr

import httpx

from app.core.config import get_settings
from app.integrations.base import AdapterDispatchResult

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class EmailAdapter:
    def __init__(self, http_client: httpx.Client | None = None) -> None:
        self.settings = get_settings()
        self._http_client = http_client

    @property
    def is_configured(self) -> bool:
        return self.settings.is_email_configured

    @staticmethod
    def is_valid_email(address: str | None) -> bool:
        return bool(address and EMAIL_REGEX.match(address.strip()))

    def send_email(
        self,
        recipient: str | None,
        subject: str,
        body: str,
        *,
        idempotency_key: str | None = None,
    ) -> AdapterDispatchResult:
        if not recipient or not recipient.strip():
            return AdapterDispatchResult(
                dispatched=False,
                status="missing_recipient",
                reason="No recipient email address on lead record",
            )
        clean_recipient = recipient.strip()
        if not self.is_valid_email(clean_recipient):
            return AdapterDispatchResult(
                dispatched=False,
                status="invalid_recipient",
                reason=f"Invalid recipient email address: {clean_recipient}",
            )
        if not self.is_configured:
            return AdapterDispatchResult(
                dispatched=False,
                status="unconfigured",
                reason="Email provider (SMTP or Resend) is not configured; configure EMAIL_PROVIDER in backend/.env.",
            )

        if self.settings.email_provider == "resend":
            return self._send_via_resend(
                clean_recipient, subject, body, idempotency_key=idempotency_key
            )
        return self._send_via_smtp(clean_recipient, subject, body)

    def _send_via_smtp(self, recipient: str, subject: str, body: str) -> AdapterDispatchResult:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = formataddr(
            (self.settings.email_from_name, self.settings.email_from_address or "")
        )
        msg["To"] = recipient
        msg.set_content(body)

        host = self.settings.smtp_host or ""
        port = self.settings.smtp_port
        try:
            if port == 465 and not self.settings.smtp_use_tls:
                with smtplib.SMTP_SSL(host, port, timeout=15) as server:
                    if self.settings.smtp_username and self.settings.smtp_password:
                        server.login(self.settings.smtp_username, self.settings.smtp_password)
                    server.send_message(msg)
            else:
                with smtplib.SMTP(host, port, timeout=15) as server:
                    if self.settings.smtp_use_tls:
                        server.starttls()
                    if self.settings.smtp_username and self.settings.smtp_password:
                        server.login(self.settings.smtp_username, self.settings.smtp_password)
                    server.send_message(msg)
            return AdapterDispatchResult(
                dispatched=True,
                status="sent",
                external_id=msg.get("Message-ID"),
            )
        except smtplib.SMTPRecipientsRefused as exc:
            return AdapterDispatchResult(
                dispatched=False,
                status="rejected",
                reason=f"Recipient refused by SMTP server: {exc}",
            )
        except (smtplib.SMTPException, OSError) as exc:
            return AdapterDispatchResult(
                dispatched=False,
                status="failed",
                reason=f"SMTP delivery error: {exc}",
            )

    def _send_via_resend(
        self,
        recipient: str,
        subject: str,
        body: str,
        *,
        idempotency_key: str | None = None,
    ) -> AdapterDispatchResult:
        headers = {
            "Authorization": f"Bearer {self.settings.resend_api_key}",
            "Content-Type": "application/json",
        }
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key[:256]

        payload = {
            "from": formataddr(
                (self.settings.email_from_name, self.settings.email_from_address or "")
            ),
            "to": [recipient],
            "subject": subject,
            "text": body,
        }
        try:
            if self._http_client is not None:
                resp = self._http_client.post(
                    "https://api.resend.com/emails", headers=headers, json=payload, timeout=15.0
                )
            else:
                with httpx.Client(timeout=15.0) as client:
                    resp = client.post(
                        "https://api.resend.com/emails", headers=headers, json=payload
                    )
            if resp.status_code in {200, 201}:
                data = resp.json()
                return AdapterDispatchResult(
                    dispatched=True,
                    status="sent",
                    external_id=data.get("id"),
                )
            if resp.status_code in {400, 422}:
                return AdapterDispatchResult(
                    dispatched=False,
                    status="rejected",
                    reason=f"Resend rejected email ({resp.status_code}): {resp.text[:300]}",
                )
            return AdapterDispatchResult(
                dispatched=False,
                status="failed",
                reason=f"Resend API error ({resp.status_code}): {resp.text[:300]}",
            )
        except httpx.HTTPError as exc:
            return AdapterDispatchResult(
                dispatched=False,
                status="failed",
                reason=f"Resend transport error: {exc}",
            )
