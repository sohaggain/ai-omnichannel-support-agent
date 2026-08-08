"""
Slack integration used for human-in-the-loop escalation notifications.

The AI agent never messages customers on Slack's behalf; Slack is used
purely as an internal notification/handoff channel for human agents.
"""
import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

from src.config import get_settings
from src.utils.logger import get_logger

logger = get_logger(__name__)
SLACK_API_URL = "https://slack.com/api/chat.postMessage"


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=8))
def send_escalation_message(summary: str, conversation_url: str | None = None) -> str | None:
    """
    Post an escalation notice to the configured Slack channel.

    Returns the Slack message `ts` (used later to thread replies), or None
    if Slack is not configured (safe no-op in local/dev environments).
    """
    settings = get_settings()
    if not settings.slack_bot_token:
        logger.warning("slack_not_configured_skipping_escalation")
        return None

    text = f":rotating_light: *Support escalation*\n{summary}"
    if conversation_url:
        text += f"\n<{conversation_url}|View conversation>"

    headers = {"Authorization": f"Bearer {settings.slack_bot_token}"}
    payload = {"channel": settings.slack_escalation_channel, "text": text}

    with httpx.Client(timeout=10) as client:
        response = client.post(SLACK_API_URL, headers=headers, json=payload)
        response.raise_for_status()
        data = response.json()
        if not data.get("ok"):
            logger.error("slack_post_failed", error=data.get("error"))
            return None
        return data.get("ts")
