"""WhatsApp Cloud API (Meta) integration: send outbound text messages."""
import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

from src.config import get_settings
from src.utils.logger import get_logger

logger = get_logger(__name__)


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=8))
def send_text_message(to_phone: str, text: str) -> str | None:
    settings = get_settings()
    if not (settings.whatsapp_access_token and settings.whatsapp_phone_number_id):
        logger.warning("whatsapp_not_configured_skipping_send", to=to_phone)
        return None

    url = f"https://graph.facebook.com/v20.0/{settings.whatsapp_phone_number_id}/messages"
    headers = {"Authorization": f"Bearer {settings.whatsapp_access_token}"}
    payload = {
        "messaging_product": "whatsapp",
        "to": to_phone,
        "type": "text",
        "text": {"body": text[:4096]},  # WhatsApp text message limit
    }

    with httpx.Client(timeout=10) as client:
        response = client.post(url, headers=headers, json=payload)
        response.raise_for_status()
        data = response.json()
        message_id = data.get("messages", [{}])[0].get("id")
        logger.info("whatsapp_message_sent", to=to_phone, message_id=message_id)
        return message_id


def parse_webhook_payload(payload: dict) -> list[dict]:
    """
    Extract normalized inbound messages from a WhatsApp Cloud API webhook
    body. A single webhook call can contain multiple messages/entries.
    """
    normalized = []
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            contacts = {c["wa_id"]: c.get("profile", {}).get("name") for c in value.get("contacts", [])}
            for msg in value.get("messages", []):
                if msg.get("type") != "text":
                    continue  # media/interactive messages: extend as needed
                normalized.append(
                    {
                        "external_id": msg["from"],
                        "display_name": contacts.get(msg["from"]),
                        "text": msg["text"]["body"],
                        "provider_message_id": msg["id"],
                    }
                )
    return normalized
