"""
CRM service layer.

Design decision: the internal Postgres-backed CRM (Contact/Ticket tables)
is the source of truth by default (`CRM_PROVIDER=internal`). This keeps the
system fully functional with zero external CRM credentials. When
`CRM_PROVIDER=hubspot` (or `gohighlevel`), the same interface additionally
mirrors ticket writes to the external CRM via `src/integrations/`, so the
AI agent's tool-calling code never has to know which CRM is active.
"""
from sqlalchemy.orm import Session

from src.config import get_settings
from src.db.models import Channel, Contact, Ticket, TicketStatus
from src.utils.logger import get_logger

logger = get_logger(__name__)


def get_or_create_contact(
    db: Session, channel: Channel, external_id: str, display_name: str | None = None, email: str | None = None
) -> Contact:
    contact = (
        db.query(Contact)
        .filter(Contact.channel == channel, Contact.external_id == external_id)
        .one_or_none()
    )
    if contact:
        # Backfill display name / email if we now have them and didn't before.
        changed = False
        if display_name and not contact.display_name:
            contact.display_name = display_name
            changed = True
        if email and not contact.email:
            contact.email = email
            changed = True
        if changed:
            db.commit()
        return contact

    contact = Contact(channel=channel, external_id=external_id, display_name=display_name, email=email)
    db.add(contact)
    db.commit()
    db.refresh(contact)
    logger.info("contact_created", contact_id=contact.id, channel=channel.value)
    return contact


def create_ticket(db: Session, contact: Contact, subject: str, summary: str, conversation_id: str | None = None) -> Ticket:
    """
    Create a support ticket. Fails safe: if the external CRM mirror call
    fails, the internal ticket is still committed and the failure is logged
    for retry — a customer-facing escalation should never be silently lost
    because a third-party API call failed.
    """
    ticket = Ticket(
        contact_id=contact.id,
        conversation_id=conversation_id,
        subject=subject[:255],
        summary=summary,
        status=TicketStatus.open,
    )
    db.add(ticket)
    db.commit()
    db.refresh(ticket)
    logger.info("ticket_created", ticket_id=ticket.id, contact_id=contact.id)

    settings = get_settings()
    if settings.crm_provider != "internal":
        _mirror_to_external_crm(ticket, contact)

    return ticket


def _mirror_to_external_crm(ticket: Ticket, contact: Contact) -> None:
    settings = get_settings()
    try:
        if settings.crm_provider == "hubspot":
            from src.integrations.hubspot_client import create_hubspot_ticket

            external_id = create_hubspot_ticket(ticket, contact)
        elif settings.crm_provider == "gohighlevel":
            from src.integrations.gohighlevel_client import create_ghl_ticket

            external_id = create_ghl_ticket(ticket, contact)
        else:
            return
        ticket.external_crm_id = external_id
    except Exception as exc:  # noqa: BLE001 - deliberately broad: never let CRM mirroring break the flow
        logger.error("external_crm_mirror_failed", ticket_id=ticket.id, provider=settings.crm_provider, error=str(exc))


def update_ticket_status(db: Session, ticket: Ticket, status: TicketStatus) -> Ticket:
    ticket.status = status
    db.commit()
    db.refresh(ticket)
    return ticket
