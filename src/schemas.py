"""
Shared Pydantic schemas.

`InboundMessage` is the normalized contract that every channel adapter
(website, WhatsApp, email, Messenger) must produce. The AI agent orchestrator
never needs to know which channel a message came from beyond this schema —
this is what keeps channel-specific parsing isolated from AI/business logic.
"""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field

ChannelName = Literal["website", "whatsapp", "email", "messenger"]


class InboundMessage(BaseModel):
    channel: ChannelName
    external_id: str = Field(..., description="Stable per-channel identifier: phone, PSID, email, session id")
    display_name: str | None = None
    email: EmailStr | None = None
    text: str = Field(..., min_length=1, max_length=8000)
    provider_message_id: str | None = Field(
        default=None, description="Provider's own message id, used for idempotent dedup"
    )
    received_at: datetime = Field(default_factory=datetime.utcnow)


class AgentReply(BaseModel):
    text: str
    escalated: bool = False
    ticket_id: str | None = None
    sources: list[str] = Field(default_factory=list, description="Knowledge base sources cited in the answer")


class WebsiteChatRequest(BaseModel):
    session_id: str = Field(..., description="Client-generated stable session identifier")
    display_name: str | None = None
    email: EmailStr | None = None
    message: str = Field(..., min_length=1, max_length=8000)


class WebsiteChatResponse(BaseModel):
    reply: str
    escalated: bool
    conversation_id: str
    sources: list[str] = Field(default_factory=list)


class TicketCreateRequest(BaseModel):
    contact_id: str
    conversation_id: str | None = None
    subject: str
    summary: str


class HealthResponse(BaseModel):
    status: Literal["ok"]
    app_env: str
