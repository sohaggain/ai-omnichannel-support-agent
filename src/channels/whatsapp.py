"""WhatsApp Cloud API webhook channel."""
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from src.agent.orchestrator import handle_customer_message
from src.channels.base import inbound_rate_limiter
from src.config import get_settings
from src.db.session import get_db
from src.integrations.whatsapp_client import parse_webhook_payload, send_text_message
from src.schemas import InboundMessage
from src.utils.logger import get_logger
from src.utils.security import verify_meta_signature

logger = get_logger(__name__)
router = APIRouter(prefix="/channels/whatsapp", tags=["whatsapp"])


@router.get("/webhook")
def verify_webhook(
    hub_mode: str = Query(..., alias="hub.mode"),
    hub_verify_token: str = Query(..., alias="hub.verify_token"),
    hub_challenge: str = Query(..., alias="hub.challenge"),
):
    """Meta's one-time webhook verification handshake."""
    settings = get_settings()
    if hub_mode == "subscribe" and hub_verify_token == settings.whatsapp_verify_token:
        return int(hub_challenge)
    raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Verification token mismatch.")


@router.post("/webhook")
async def receive_webhook(request: Request, db: Session = Depends(get_db)):
    settings = get_settings()
    raw_body = await request.body()

    signature = request.headers.get("X-Hub-Signature-256", "")
    if settings.whatsapp_app_secret and not verify_meta_signature(settings.whatsapp_app_secret, raw_body, signature):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Invalid webhook signature.")

    payload = await request.json()
    messages = parse_webhook_payload(payload)

    for msg in messages:
        if not inbound_rate_limiter.allow(f"whatsapp:{msg['external_id']}"):
            logger.warning("whatsapp_rate_limited", external_id=msg["external_id"])
            continue

        inbound = InboundMessage(
            channel="whatsapp",
            external_id=msg["external_id"],
            display_name=msg.get("display_name"),
            text=msg["text"],
            provider_message_id=msg.get("provider_message_id"),
        )
        reply = handle_customer_message(db, inbound)
        if reply.text:
            send_text_message(msg["external_id"], reply.text)

    # Always return 200 quickly so Meta doesn't retry/disable the webhook.
    return {"status": "received"}
