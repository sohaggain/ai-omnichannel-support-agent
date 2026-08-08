"""
Website chat widget channel.

Unlike WhatsApp/Messenger/Email, this channel is a direct synchronous
request/response API meant to be called from a JS chat widget embedded on
the company website — no external provider webhook is involved.
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from src.agent.orchestrator import handle_customer_message
from src.channels.base import inbound_rate_limiter
from src.db.session import get_db
from src.schemas import InboundMessage, WebsiteChatRequest, WebsiteChatResponse

router = APIRouter(prefix="/channels/website", tags=["website"])


@router.post("/chat", response_model=WebsiteChatResponse)
def chat(payload: WebsiteChatRequest, db: Session = Depends(get_db)) -> WebsiteChatResponse:
    if not inbound_rate_limiter.allow(f"website:{payload.session_id}"):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, detail="Too many messages. Please slow down.")

    inbound = InboundMessage(
        channel="website",
        external_id=payload.session_id,
        display_name=payload.display_name,
        email=payload.email,
        text=payload.message,
    )
    reply = handle_customer_message(db, inbound)

    return WebsiteChatResponse(
        reply=reply.text,
        escalated=reply.escalated,
        conversation_id=payload.session_id,
        sources=reply.sources,
    )
