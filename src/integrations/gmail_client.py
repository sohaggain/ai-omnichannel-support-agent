"""
Gmail integration (Google Workspace API, OAuth2).

Two responsibilities:
1. `send_reply` — send the AI/human agent's reply back to the customer.
2. `parse_inbound_payload` — normalize a Gmail push-notification / polled
   message into a plain dict the `email` channel adapter can consume.

Requires GMAIL_CLIENT_ID / GMAIL_CLIENT_SECRET / GMAIL_REFRESH_TOKEN to be
set (see .env.example and docs/setup.md for the OAuth2 consent steps).
Without credentials, `send_reply` logs and no-ops rather than raising, so
the rest of the system remains testable/runnable without live Gmail access.
"""
import base64
from email.mime.text import MIMEText

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

from src.config import get_settings
from src.utils.logger import get_logger

logger = get_logger(__name__)

SCOPES = ["https://www.googleapis.com/auth/gmail.send", "https://www.googleapis.com/auth/gmail.readonly"]


def _get_credentials() -> Credentials | None:
    settings = get_settings()
    if not (settings.gmail_client_id and settings.gmail_client_secret and settings.gmail_refresh_token):
        return None
    creds = Credentials(
        token=None,
        refresh_token=settings.gmail_refresh_token,
        client_id=settings.gmail_client_id,
        client_secret=settings.gmail_client_secret,
        token_uri="https://oauth2.googleapis.com/token",
        scopes=SCOPES,
    )
    creds.refresh(Request())
    return creds


def send_reply(to_address: str, subject: str, body_text: str, thread_id: str | None = None) -> str | None:
    settings = get_settings()
    creds = _get_credentials()
    if creds is None:
        logger.warning("gmail_not_configured_skipping_send", to=to_address)
        return None

    service = build("gmail", "v1", credentials=creds)
    message = MIMEText(body_text)
    message["to"] = to_address
    message["from"] = settings.gmail_support_address
    message["subject"] = subject if subject.lower().startswith("re:") else f"Re: {subject}"

    raw = base64.urlsafe_b64encode(message.as_bytes()).decode()
    body = {"raw": raw}
    if thread_id:
        body["threadId"] = thread_id

    sent = service.users().messages().send(userId="me", body=body).execute()
    logger.info("gmail_reply_sent", to=to_address, message_id=sent.get("id"))
    return sent.get("id")


def parse_inbound_payload(payload: dict) -> dict:
    """
    Normalize a raw Gmail message resource (as returned by
    `users.messages.get`) into {external_id, display_name, email, text,
    provider_message_id}. Header parsing kept intentionally simple; extend
    for multipart/HTML bodies as needed.
    """
    headers = {h["name"].lower(): h["value"] for h in payload.get("payload", {}).get("headers", [])}
    from_header = headers.get("from", "")
    email_address = from_header.split("<")[-1].rstrip(">") if "<" in from_header else from_header
    display_name = from_header.split("<")[0].strip().strip('"') if "<" in from_header else None

    snippet = payload.get("snippet", "")
    return {
        "external_id": email_address,
        "email": email_address,
        "display_name": display_name or None,
        "text": snippet,
        "provider_message_id": payload.get("id"),
        "subject": headers.get("subject", "(no subject)"),
        "thread_id": payload.get("threadId"),
    }
