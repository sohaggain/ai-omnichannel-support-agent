from unittest.mock import patch

from src.agent.tools import ToolContext, execute_create_support_ticket, execute_escalate_to_human
from src.crm.service import get_or_create_contact
from src.db.models import Channel, Conversation, EscalationEvent


def _make_conversation(db_session, external_id="+8801000000001"):
    contact = get_or_create_contact(db_session, Channel.whatsapp, external_id=external_id)
    conversation = Conversation(contact_id=contact.id, channel=Channel.whatsapp)
    db_session.add(conversation)
    db_session.commit()
    db_session.refresh(conversation)
    return contact, conversation


def test_execute_create_support_ticket_creates_row(db_session):
    contact, conversation = _make_conversation(db_session)
    ctx = ToolContext(db=db_session, contact=contact, conversation_id=conversation.id)

    result = execute_create_support_ticket(ctx, subject="Late delivery", summary="Order has not arrived in 10 days.")

    assert result["status"] == "open"
    assert result["ticket_id"]


def test_execute_escalate_to_human_persists_event_even_if_slack_unconfigured(db_session):
    contact, conversation = _make_conversation(db_session)
    ctx = ToolContext(db=db_session, contact=contact, conversation_id=conversation.id)

    with patch("src.agent.tools.send_escalation_message", return_value=None) as mock_slack:
        result = execute_escalate_to_human(ctx, reason="Customer is upset about a billing error.")

    mock_slack.assert_called_once()
    assert result["escalated"] is True
    assert result["slack_message_ts"] is None

    events = db_session.query(EscalationEvent).filter(EscalationEvent.conversation_id == conversation.id).all()
    assert len(events) == 1
    assert events[0].reason == "Customer is upset about a billing error."
