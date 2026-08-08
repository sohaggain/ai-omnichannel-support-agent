"""
Optional GoHighLevel CRM mirror integration (used only when
CRM_PROVIDER=gohighlevel).
"""
import httpx

from src.config import get_settings
from src.db.models import Contact, Ticket

GHL_TICKETS_URL = "https://services.leadconnectorhq.com/tickets/"


def create_ghl_ticket(ticket: Ticket, contact: Contact) -> str | None:
    settings = get_settings()
    if not settings.gohighlevel_api_key:
        return None

    headers = {
        "Authorization": f"Bearer {settings.gohighlevel_api_key}",
        "Version": "2021-07-28",
    }
    payload = {"title": ticket.subject, "description": ticket.summary}
    with httpx.Client(timeout=10) as client:
        response = client.post(GHL_TICKETS_URL, headers=headers, json=payload)
        response.raise_for_status()
        return response.json().get("id")
