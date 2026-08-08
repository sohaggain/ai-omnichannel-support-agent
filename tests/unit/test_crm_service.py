from src.crm.service import create_ticket, get_or_create_contact
from src.db.models import Channel, TicketStatus


def test_get_or_create_contact_creates_new(db_session):
    contact = get_or_create_contact(db_session, Channel.whatsapp, external_id="+8801000000000")
    assert contact.id is not None
    assert contact.channel == Channel.whatsapp


def test_get_or_create_contact_is_idempotent(db_session):
    first = get_or_create_contact(db_session, Channel.whatsapp, external_id="+8801000000000")
    second = get_or_create_contact(db_session, Channel.whatsapp, external_id="+8801000000000")
    assert first.id == second.id


def test_get_or_create_contact_backfills_display_name(db_session):
    get_or_create_contact(db_session, Channel.website, external_id="session-1")
    updated = get_or_create_contact(db_session, Channel.website, external_id="session-1", display_name="Rakib")
    assert updated.display_name == "Rakib"


def test_create_ticket_defaults_to_open_status(db_session):
    contact = get_or_create_contact(db_session, Channel.email, external_id="user@example.com")
    ticket = create_ticket(db_session, contact, subject="Refund request", summary="Customer wants a refund for order #123.")
    assert ticket.status == TicketStatus.open
    assert ticket.contact_id == contact.id


def test_create_ticket_truncates_long_subject(db_session):
    contact = get_or_create_contact(db_session, Channel.website, external_id="session-2")
    long_subject = "x" * 300
    ticket = create_ticket(db_session, contact, subject=long_subject, summary="details")
    assert len(ticket.subject) == 255
