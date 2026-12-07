import html
import logging
import os
import re
import smtplib
import ssl
from email.message import EmailMessage
from pathlib import Path
from urllib.parse import urlparse

import requests
from dotenv import load_dotenv

logger = logging.getLogger(__name__)

BACKEND_DIR = Path(__file__).resolve().parents[2]
ENV_FILE = BACKEND_DIR / ".env"
load_dotenv(dotenv_path=ENV_FILE, override=False)

RESEND_EMAILS_URL = "https://api.resend.com/emails"
RESEND_TIMEOUT_SECONDS = 10

_SIMPLE_EMAIL_RE = re.compile(r"^[^@\s<>]+@[^@\s<>]+\.[^@\s<>]+$")
_DISPLAY_EMAIL_RE = re.compile(r"^[^<>]+<\s*([^@\s<>]+@[^@\s<>]+\.[^@\s<>]+)\s*>$")


class EmailServiceError(Exception):
    """Base error for transactional email configuration and delivery failures."""

    def __init__(self, message: str, *, status_code: int = 503) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class EmailConfigurationError(EmailServiceError):
    """Raised when server email provider credentials or URLs are incomplete or invalid."""


class EmailDeliveryError(EmailServiceError):
    """Raised when the upstream email provider fails to accept the message."""


def _is_valid_sender(value: str) -> bool:
    sender = (value or "").strip()
    if not sender:
        return False
    return bool(_SIMPLE_EMAIL_RE.fullmatch(sender) or _DISPLAY_EMAIL_RE.fullmatch(sender))


def _get_smtp_config() -> dict:
    try:
        port = int(os.getenv("SMTP_PORT", "587"))
    except ValueError:
        port = 587

    return {
        "host": os.getenv("SMTP_HOST", "").strip(),
        "port": port,
        "username": os.getenv("SMTP_USERNAME", "").strip(),
        "password": os.getenv("SMTP_PASSWORD", "").strip(),
        "from_email": os.getenv("SMTP_FROM_EMAIL", "").strip(),
        "use_ssl": os.getenv("SMTP_USE_SSL", "false").strip().lower() == "true"
        or port == 465,
    }


def _is_smtp_configured(smtp_cfg: dict | None = None) -> bool:
    cfg = smtp_cfg or _get_smtp_config()
    return bool(
        cfg["host"]
        and cfg["username"]
        and cfg["password"]
        and _is_valid_sender(cfg["from_email"])
    )


def get_reset_frontend_base_url() -> str:
    """
    Resolve the frontend reset-password URL cleanly from FRONTEND_URL
    (or legacy FRONTEND_RESET_URL fallback), validating HTTP(S) scheme.
    """
    frontend_url = os.getenv("FRONTEND_URL", "").strip()
    legacy_reset_url = os.getenv("FRONTEND_RESET_URL", "").strip()

    if frontend_url:
        parsed = urlparse(frontend_url)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise EmailConfigurationError(
                "Server FRONTEND_URL configuration is invalid."
            )
        clean = frontend_url.rstrip("/")
        if clean.endswith("/reset-password"):
            return clean
        return f"{clean}/reset-password"

    if legacy_reset_url:
        parsed = urlparse(legacy_reset_url)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise EmailConfigurationError(
                "Server FRONTEND_RESET_URL configuration is invalid."
            )
        return legacy_reset_url.rstrip("/")

    return "http://localhost:5173/reset-password"


def build_password_reset_link(raw_token: str) -> str:
    """Construct the password reset URL for the React reset-password route."""
    base_url = get_reset_frontend_base_url()
    return f"{base_url}?token={raw_token}"


def resolve_email_provider() -> str:
    """
    Determine which email provider is active without inspecting user records.
    Returns one of: 'resend', 'smtp', 'console'.
    """
    explicit_mode = os.getenv("RESET_EMAIL_MODE", "").strip().lower()
    resend_api_key = os.getenv("RESEND_API_KEY", "").strip()
    email_from = (
        os.getenv("EMAIL_FROM") or os.getenv("SMTP_FROM_EMAIL") or ""
    ).strip()

    if explicit_mode == "smtp":
        if not _is_smtp_configured():
            raise EmailConfigurationError(
                "Password reset SMTP configuration is incomplete on the server."
            )
        return "smtp"

    if explicit_mode == "resend" or resend_api_key:
        if not resend_api_key:
            raise EmailConfigurationError(
                "Resend API key is missing on the server."
            )
        if not _is_valid_sender(email_from):
            raise EmailConfigurationError(
                "Sender address EMAIL_FROM is missing or invalid on the server."
            )
        get_reset_frontend_base_url()
        return "resend"

    if explicit_mode == "console":
        get_reset_frontend_base_url()
        return "console"

    if explicit_mode:
        raise EmailConfigurationError(
            "Invalid RESET_EMAIL_MODE configuration on the server."
        )

    raise EmailConfigurationError(
        "Email delivery provider is not configured on the server."
    )


def _render_reset_email_content(
    reset_link: str, expire_minutes: int
) -> tuple[str, str, str]:
    subject = "MediRaksha AI — Reset Your Password"

    text_body = (
        "Hello,\n\n"
        "We received a request to reset the password for your MediRaksha AI account.\n\n"
        f"Use the link below to set a new password:\n{reset_link}\n\n"
        f"For your security, this link expires in {expire_minutes} minutes and can only be used once.\n"
        "If you did not request a password reset, you can safely ignore this email.\n\n"
        "MediRaksha AI Security Team"
    )

    escaped_link = html.escape(reset_link, quote=True)
    html_body = f"""<!DOCTYPE html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>Reset Your MediRaksha AI Password</title>
  </head>
  <body style="margin:0;padding:0;background-color:#f4f7fb;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;color:#0f172a;">
    <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="padding:32px 16px;">
      <tr>
        <td align="center">
          <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:560px;background-color:#ffffff;border:1px solid #e2e8f0;border-radius:16px;overflow:hidden;">
            <tr>
              <td style="background:linear-gradient(135deg,#0a192f 0%,#1d4ed8 100%);padding:24px 28px;">
                <p style="margin:0;font-size:12px;font-weight:700;letter-spacing:0.14em;text-transform:uppercase;color:#67e8f9;">
                  MediRaksha AI
                </p>
                <h1 style="margin:6px 0 0;font-size:20px;font-weight:700;color:#ffffff;">
                  Password Reset Request
                </h1>
              </td>
            </tr>
            <tr>
              <td style="padding:28px;">
                <p style="margin:0 0 14px;font-size:15px;line-height:1.6;color:#334155;">
                  Hello,
                </p>
                <p style="margin:0 0 22px;font-size:15px;line-height:1.6;color:#334155;">
                  We received a request to reset your MediRaksha AI workspace password. Select the button below to create a new password.
                </p>
                <table role="presentation" cellspacing="0" cellpadding="0" style="margin:0 0 24px;">
                  <tr>
                    <td style="border-radius:10px;background-color:#2563eb;">
                      <a href="{escaped_link}" target="_blank" rel="noopener noreferrer" style="display:inline-block;padding:13px 26px;font-size:14px;font-weight:600;color:#ffffff;text-decoration:none;">
                        Reset Password
                      </a>
                    </td>
                  </tr>
                </table>
                <p style="margin:0 0 8px;font-size:13px;line-height:1.5;color:#475569;">
                  This secure link expires in <strong>{expire_minutes} minutes</strong> and can only be used once.
                </p>
                <p style="margin:0 0 18px;font-size:13px;line-height:1.5;color:#475569;">
                  If you did not request this password reset, no action is needed and your current password remains active.
                </p>
                <div style="border-top:1px solid #e2e8f0;padding-top:16px;">
                  <p style="margin:0 0 6px;font-size:12px;font-weight:600;color:#64748b;">
                    Having trouble with the button? Copy and open this URL:
                  </p>
                  <p style="margin:0;font-size:12px;line-height:1.5;word-break:break-all;color:#2563eb;">
                    {escaped_link}
                  </p>
                </div>
              </td>
            </tr>
            <tr>
              <td style="background-color:#f8fafc;border-top:1px solid #e2e8f0;padding:14px 28px;font-size:11px;color:#64748b;">
                MediRaksha AI Security Team · Healthcare Supply Intelligence
              </td>
            </tr>
          </table>
        </td>
      </tr>
    </table>
  </body>
</html>"""

    return subject, text_body, html_body


def _send_via_resend(to_email: str, reset_link: str, expire_minutes: int) -> None:
    resend_api_key = os.getenv("RESEND_API_KEY", "").strip()
    email_from = (
        os.getenv("EMAIL_FROM") or os.getenv("SMTP_FROM_EMAIL") or ""
    ).strip()

    if not resend_api_key or not _is_valid_sender(email_from):
        raise EmailConfigurationError(
            "Resend email configuration is incomplete on the server."
        )

    subject, text_body, html_body = _render_reset_email_content(
        reset_link, expire_minutes
    )

    headers = {
        "Authorization": f"Bearer {resend_api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "from": email_from,
        "to": [to_email],
        "subject": subject,
        "html": html_body,
        "text": text_body,
    }

    try:
        response = requests.post(
            RESEND_EMAILS_URL,
            headers=headers,
            json=payload,
            timeout=RESEND_TIMEOUT_SECONDS,
        )
    except requests.Timeout:
        logger.error("Resend email delivery request timed out.")
        raise EmailDeliveryError(
            "Email delivery service timed out. Please try again later."
        )
    except requests.RequestException as exc:
        logger.error("Resend email network error (%s).", type(exc).__name__)
        raise EmailDeliveryError(
            "Unable to connect to the email delivery service. Please try again later."
        )

    if response.status_code >= 400:
        logger.error(
            "Resend API rejected password reset email (status=%s).",
            response.status_code,
        )
        raise EmailDeliveryError(
            "Unable to send password reset email right now. Please try again later."
        )

    try:
        data = response.json()
    except ValueError:
        logger.error("Resend API returned non-JSON response.")
        raise EmailDeliveryError(
            "Unexpected response from email delivery service."
        )

    if not isinstance(data, dict) or not data.get("id"):
        logger.error("Resend API response missing message id.")
        raise EmailDeliveryError(
            "Email delivery confirmation was not received from the provider."
        )


def _send_via_smtp(to_email: str, reset_link: str, expire_minutes: int) -> None:
    smtp_cfg = _get_smtp_config()
    if not _is_smtp_configured(smtp_cfg):
        raise EmailConfigurationError("SMTP configuration is incomplete.")

    subject, text_body, html_body = _render_reset_email_content(
        reset_link, expire_minutes
    )

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = smtp_cfg["from_email"]
    message["To"] = to_email
    message.set_content(text_body)
    message.add_alternative(html_body, subtype="html")

    tls_context = ssl.create_default_context()
    try:
        if smtp_cfg["use_ssl"]:
            with smtplib.SMTP_SSL(
                smtp_cfg["host"],
                smtp_cfg["port"],
                timeout=15,
                context=tls_context,
            ) as server:
                server.login(smtp_cfg["username"], smtp_cfg["password"])
                server.send_message(message)
        else:
            with smtplib.SMTP(
                smtp_cfg["host"],
                smtp_cfg["port"],
                timeout=15,
            ) as server:
                server.ehlo()
                server.starttls(context=tls_context)
                server.ehlo()
                server.login(smtp_cfg["username"], smtp_cfg["password"])
                server.send_message(message)
    except (smtplib.SMTPException, OSError) as exc:
        logger.error("SMTP email delivery failed (%s).", type(exc).__name__)
        raise EmailDeliveryError(
            "Unable to send password reset email right now. Please try again later."
        )


def send_password_reset_email(
    to_email: str,
    reset_link: str,
    *,
    expire_minutes: int = 20,
) -> bool:
    """
    Deliver a password reset email through the configured provider.
    Returns True if an outbound email was dispatched, False in console mode.
    Never logs API keys, reset tokens, or reset links.
    """
    provider = resolve_email_provider()

    if provider == "console":
        logger.info(
            "Password reset token generated in console mode; outbound email skipped because no transactional email provider is enabled."
        )
        return False

    if provider == "resend":
        _send_via_resend(to_email, reset_link, expire_minutes)
        return True

    if provider == "smtp":
        _send_via_smtp(to_email, reset_link, expire_minutes)
        return True

    raise EmailConfigurationError(
        "Email delivery provider is not configured on the server."
    )
