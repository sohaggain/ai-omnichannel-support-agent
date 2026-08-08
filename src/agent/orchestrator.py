"""
AI agent orchestrator: the Claude tool-calling loop that turns a customer
message + conversation history into a reply, optionally invoking tools
(RAG search, ticket creation, human escalation) along the way.

This module is channel-agnostic. Every channel adapter calls
`handle_customer_message()` with a normalized `InboundMessage` and gets
back an `AgentReply`.
"""
import json
from pathlib import Path

import anthropic
from sqlalchemy.orm import Session

from src.agent.tools import TOOL_EXECUTORS, TOOL_SCHEMAS, ToolContext
from src.config import get_settings
from src.crm.service import get_or_create_contact
from src.db.models import Channel, Conversation, Message, MessageDirection, MessageSender
from src.schemas import AgentReply, InboundMessage
from src.utils.logger import get_logger

logger = get_logger(__name__)

_PROMPTS_DIR = Path(__file__).resolve().parent.parent.parent / "prompts"
SYSTEM_PROMPT = (_PROMPTS_DIR / "system_prompt.txt").read_text(encoding="utf-8")
AGENT_GUARDRAILS = (_PROMPTS_DIR / "agent_prompt.txt").read_text(encoding="utf-8")

MAX_TOOL_ITERATIONS = 4
MAX_HISTORY_MESSAGES = 20


def _get_client() -> anthropic.Anthropic:
    settings = get_settings()
    if not settings.anthropic_api_key:
        raise RuntimeError(
            "ANTHROPIC_API_KEY is not configured. Set it in your .env file before running the agent."
        )
    return anthropic.Anthropic(api_key=settings.anthropic_api_key)


def _get_or_create_conversation(db: Session, contact_id: str, channel: Channel) -> Conversation:
    conversation = (
        db.query(Conversation)
        .filter(Conversation.contact_id == contact_id, Conversation.is_escalated.is_(False))
        .order_by(Conversation.updated_at.desc())
        .first()
    )
    if conversation:
        return conversation
    conversation = Conversation(contact_id=contact_id, channel=channel)
    db.add(conversation)
    db.commit()
    db.refresh(conversation)
    return conversation


def _load_history(db: Session, conversation_id: str) -> list[dict]:
    messages = (
        db.query(Message)
        .filter(Message.conversation_id == conversation_id)
        .order_by(Message.created_at.desc())
        .limit(MAX_HISTORY_MESSAGES)
        .all()
    )
    history = []
    for m in reversed(messages):
        role = "user" if m.direction == MessageDirection.inbound else "assistant"
        history.append({"role": role, "content": m.content})
    return history


def _is_duplicate(db: Session, provider_message_id: str | None) -> bool:
    """Idempotency guard: channels/webhooks can retry delivery."""
    if not provider_message_id:
        return False
    return (
        db.query(Message).filter(Message.provider_message_id == provider_message_id).first() is not None
    )


def handle_customer_message(db: Session, inbound: InboundMessage, conversation_url: str | None = None) -> AgentReply:
    """
    Main entry point. Persists the inbound message, runs the Claude
    tool-calling loop, persists the outbound reply, and returns it.
    """
    if _is_duplicate(db, inbound.provider_message_id):
        logger.info("duplicate_message_ignored", provider_message_id=inbound.provider_message_id)
        return AgentReply(text="", escalated=False)

    channel = Channel(inbound.channel)
    contact = get_or_create_contact(
        db, channel=channel, external_id=inbound.external_id, display_name=inbound.display_name, email=inbound.email
    )
    conversation = _get_or_create_conversation(db, contact.id, channel)

    db.add(
        Message(
            conversation_id=conversation.id,
            direction=MessageDirection.inbound,
            sender=MessageSender.customer,
            content=inbound.text,
            provider_message_id=inbound.provider_message_id,
        )
    )
    db.commit()

    history = _load_history(db, conversation.id)
    ctx = ToolContext(db=db, contact=contact, conversation_id=conversation.id, conversation_url=conversation_url)

    reply_text, escalated, ticket_id, sources = _run_tool_loop(history, ctx)

    if escalated:
        conversation.is_escalated = True
        db.commit()

    db.add(
        Message(
            conversation_id=conversation.id,
            direction=MessageDirection.outbound,
            sender=MessageSender.ai_agent,
            content=reply_text,
        )
    )
    db.commit()

    return AgentReply(text=reply_text, escalated=escalated, ticket_id=ticket_id, sources=sources)


def _run_tool_loop(history: list[dict], ctx: ToolContext) -> tuple[str, bool, str | None, list[str]]:
    client = _get_client()
    settings = get_settings()
    messages = list(history)

    escalated = False
    ticket_id: str | None = None
    sources: list[str] = []

    for _ in range(MAX_TOOL_ITERATIONS):
        response = client.messages.create(
            model=settings.anthropic_model,
            max_tokens=1024,
            system=f"{SYSTEM_PROMPT}\n\n{AGENT_GUARDRAILS}",
            tools=TOOL_SCHEMAS,
            messages=messages,
        )

        tool_uses = [block for block in response.content if block.type == "tool_use"]
        text_blocks = [block.text for block in response.content if block.type == "text"]

        if not tool_uses:
            final_text = (
                "\n".join(text_blocks).strip()
                or "I'm sorry, I wasn't able to generate a response. Let me connect you with a human agent."
            )
            return final_text, escalated, ticket_id, sources

        # Assistant turn (including tool_use blocks) must be echoed back verbatim.
        messages.append({"role": "assistant", "content": response.content})

        tool_results = []
        for tool_use in tool_uses:
            executor = TOOL_EXECUTORS.get(tool_use.name)
            if executor is None:
                result: dict = {"error": f"Unknown tool: {tool_use.name}"}
            else:
                try:
                    result = executor(ctx, **tool_use.input)
                except Exception as exc:  # noqa: BLE001 - tool failures must not crash the conversation
                    logger.error("tool_execution_failed", tool=tool_use.name, error=str(exc))
                    result = {"error": "This tool failed. Consider escalating to a human instead."}

            if tool_use.name == "escalate_to_human" and result.get("escalated"):
                escalated = True
            if tool_use.name == "create_support_ticket" and "ticket_id" in result:
                ticket_id = result["ticket_id"]
            if tool_use.name == "search_knowledge_base" and "sources" in result:
                sources.extend(result["sources"])

            tool_results.append(
                {
                    "type": "tool_result",
                    "tool_use_id": tool_use.id,
                    "content": json.dumps(result),
                }
            )

        messages.append({"role": "user", "content": tool_results})

    logger.warning("tool_loop_max_iterations_reached")
    from src.agent.tools import execute_escalate_to_human

    execute_escalate_to_human(ctx, reason="Tool loop exceeded max iterations without resolution.")
    return (
        "I want to make sure this gets resolved correctly — let me get a human teammate to help you.",
        True,
        ticket_id,
        sources,
    )
