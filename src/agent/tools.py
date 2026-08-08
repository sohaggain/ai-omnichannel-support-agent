"""
Tool definitions for the AI support agent's Claude tool-calling loop.

Design principle (LLM scope containment): the LLM only ever *decides which
tool to call with which arguments*. Every tool implementation here is
deterministic Python that validates its own inputs. The LLM never directly
writes to the CRM, Slack, or any external system — it can only request
these pre-defined, side-effect-scoped actions.
"""
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session

from src.crm.service import create_ticket
from src.db.models import Contact, EscalationEvent
from src.integrations.slack_client import send_escalation_message
from src.rag.retriever import format_context, retrieve
from src.utils.logger import get_logger

logger = get_logger(__name__)

# --- Tool schemas (Anthropic tool-use format) ------------------------------

TOOL_SCHEMAS: list[dict[str, Any]] = [
    {
        "name": "search_knowledge_base",
        "description": (
            "Search the company knowledge base (FAQs, policies, product docs) for information "
            "relevant to the customer's question. Always use this before answering factual "
            "questions about products, policies, pricing, or troubleshooting."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "A focused search query derived from the customer's question."}
            },
            "required": ["query"],
        },
    },
    {
        "name": "create_support_ticket",
        "description": (
            "Create a support ticket in the CRM when the customer's issue cannot be fully "
            "resolved by the AI (e.g. requires an order lookup, refund, account change, or "
            "the customer explicitly asks for a human)."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "subject": {"type": "string", "description": "Short ticket subject line, max 100 characters."},
                "summary": {"type": "string", "description": "Summary of the issue and any relevant context for a human agent."},
            },
            "required": ["subject", "summary"],
        },
    },
    {
        "name": "escalate_to_human",
        "description": (
            "Escalate the conversation to a human support agent via Slack. Use this for "
            "angry/frustrated customers, billing disputes, anything involving legal or safety "
            "concerns, or when you are not confident you can resolve the issue correctly."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "reason": {"type": "string", "description": "Why this conversation needs a human."}
            },
            "required": ["reason"],
        },
    },
]


@dataclass
class ToolContext:
    """Runtime context passed to every tool executor for the current turn."""

    db: Session
    contact: Contact
    conversation_id: str
    conversation_url: str | None = None


def execute_search_knowledge_base(ctx: ToolContext, query: str) -> dict:
    chunks = retrieve(query)
    return {
        "context": format_context(chunks),
        "sources": [c.source for c in chunks],
    }


def execute_create_support_ticket(ctx: ToolContext, subject: str, summary: str) -> dict:
    ticket = create_ticket(ctx.db, ctx.contact, subject=subject, summary=summary, conversation_id=ctx.conversation_id)
    return {"ticket_id": ticket.id, "status": ticket.status.value}


def execute_escalate_to_human(ctx: ToolContext, reason: str) -> dict:
    contact_label = ctx.contact.display_name or ctx.contact.external_id
    summary = f"Conversation with *{contact_label}* ({ctx.contact.channel.value}) needs human attention.\nReason: {reason}"
    ts = send_escalation_message(summary, conversation_url=ctx.conversation_url)

    event = EscalationEvent(conversation_id=ctx.conversation_id, reason=reason, slack_message_ts=ts)
    ctx.db.add(event)
    ctx.db.commit()

    return {"escalated": True, "slack_message_ts": ts}


TOOL_EXECUTORS: dict[str, Callable[..., dict]] = {
    "search_knowledge_base": execute_search_knowledge_base,
    "create_support_ticket": execute_create_support_ticket,
    "escalate_to_human": execute_escalate_to_human,
}
