"""
Email (Gmail) channel.

Gmail doesn't push full message bodies to a webhook the way Meta does.
The standard production pattern is:
  Gmail `users.watch()` -> Cloud Pub/Sub push notification (emailAddress +
  historyId only) -> call `users.history.list()` to find new message IDs ->
  `users.messages.get()` for each -> process.

To keep this reference implementation runnable without a GCP Pub/Sub
subscription, `/webhook/pubsub` accepts the Pub/Sub push envelope and, if
Gmail credentials are configured, resolves new messages via the History
API. `process_gmail_message_id()` is also exposed directly so it can be
called from a polling script (see scripts/poll_gmail.py) as a simpler
alternative to standing up Pub/Sub.
"""
import base64
import json

from fastapi import APIRouter, Depends, Request
from googleapiclient.discovery import build
from sqlalchemy.orm import Session

from src.agent.orchestrator import handle_customer_message
from src.channels.base import inbound_rate_limiter
from src.db.session import get_db
from src.integrations.gmail_client import _get_credentials, parse_inbound_payload, send_reply
from src.schemas import InboundMessage
from src.utils.logger import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/channels/email", tags=["email"])


def process_gmail_message_id(db: Session, message_id: str) -> None:
    creds = _get_credentials()
    if creds is None:
        logger.warning("gmail_not_configured_cannot_process", message_id=message_id)
        return

    service = build("gmail", "v1", credentials=creds)
    raw_message = service.users().messages().get(userId="me", id=message_id, format="metadata").execute()
    parsed = parse_inbound_payload(raw_message)

    if not inbound_rate_limiter.allow(f"email:{parsed['external_id']}"):
        logger.warning("email_rate_limited", external_id=parsed["external_id"])
        return

    inbound = InboundMessage(
        channel="email",
        external_id=parsed["external_id"],
        display_name=parsed.get("display_name"),
        email=parsed.get("email"),
        text=parsed["text"],
        provider_message_id=parsed.get("provider_message_id"),
    )
    reply = handle_customer_message(db, inbound)
    if reply.text:
        send_reply(
            to_address=parsed["email"],
            subject=parsed.get("subject", "Your support request"),
            body_text=reply.text,
            thread_id=parsed.get("thread_id"),
        )


@router.post("/webhook/pubsub")
async def receive_pubsub_push(request: Request, db: Session = Depends(get_db)):
    """
    Receives a Cloud Pub/Sub push message. The `message.data` field is a
    base64-encoded JSON payload of the form {"emailAddress": ..., "historyId": ...}.
    We resolve the actual new message IDs via the Gmail History API.
    """
    envelope = await request.json()
    data_b64 = envelope.get("message", {}).get("data", "")
    if not data_b64:
        return {"status": "ignored"}

    decoded = json.loads(base64.b64decode(data_b64).decode())
    logger.info("gmail_pubsub_notification", history_id=decoded.get("historyId"))

    creds = _get_credentials()
    if creds is None:
        return {"status": "gmail_not_configured"}

    service = build("gmail", "v1", credentials=creds)
    history = service.users().history().list(userId="me", startHistoryId=decoded["historyId"]).execute()

    for record in history.get("history", []):
        for added in record.get("messagesAdded", []):
            process_gmail_message_id(db, added["message"]["id"])

    return {"status": "processed"}
