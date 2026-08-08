"""
Optional HubSpot CRM mirror integration (used only when CRM_PROVIDER=hubspot).

This is a thin, intentionally minimal integration layer: it creates a
ticket via the HubSpot Tickets API. Extend with contact upsert/association
calls as needed for a real deployment.
"""
import httpx

from src.config import get_settings
from src.db.models import Contact, Ticket

HUBSPOT_TICKETS_URL = "https://api.hubapi.com/crm/v3/objects/tickets"


def create_hubspot_ticket(ticket: Ticket, contact: Contact) -> str | None:
    settings = get_settings()
    if not settings.hubspot_access_token:
        return None

    headers = {"Authorization": f"Bearer {settings.hubspot_access_token}"}
    payload = {
        "properties": {
            "subject": ticket.subject,
            "content": ticket.summary,
            "hs_pipeline_stage": "1",
        }
    }
    with httpx.Client(timeout=10) as client:
        response = client.post(HUBSPOT_TICKETS_URL, headers=headers, json=payload)
        response.raise_for_status()
        return response.json().get("id")
