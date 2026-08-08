"""Facebook Messenger (Meta) Send API integration."""
import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

from src.config import get_settings
from src.utils.logger import get_logger

logger = get_logger(__name__)


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=8))
def send_text_message(psid: str, text: str) -> str | None:
    settings = get_settings()
    if not settings.messenger_page_access_token:
        logger.warning("messenger_not_configured_skipping_send", to=psid)
        return None

    url = "https://graph.facebook.com/v20.0/me/messages"
    params = {"access_token": settings.messenger_page_access_token}
    payload = {"recipient": {"id": psid}, "message": {"text": text[:2000]}}

    with httpx.Client(timeout=10) as client:
        response = client.post(url, params=params, json=payload)
        response.raise_for_status()
        data = response.json()
        logger.info("messenger_message_sent", to=psid, message_id=data.get("message_id"))
        return data.get("message_id")


def parse_webhook_payload(payload: dict) -> list[dict]:
    normalized = []
    for entry in payload.get("entry", []):
        for event in entry.get("messaging", []):
            message = event.get("message")
            if not message or message.get("is_echo") or "text" not in message:
                continue
            normalized.append(
                {
                    "external_id": event["sender"]["id"],
                    "display_name": None,  # requires an additional Graph API profile lookup
                    "text": message["text"],
                    "provider_message_id": message.get("mid"),
                }
            )
    return normalized
