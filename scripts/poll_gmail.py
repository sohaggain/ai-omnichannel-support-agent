#!/usr/bin/env python
"""
Simple polling alternative to the Gmail Pub/Sub push webhook.

Intended to run as a cron job / scheduled task (e.g. every 1-2 minutes) in
environments where standing up a Cloud Pub/Sub subscription is overkill.
Fetches unread messages in the support label/inbox and processes each
through the same orchestrator used by the webhook path.

Usage:
    python scripts/poll_gmail.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from googleapiclient.discovery import build  # noqa: E402

from src.channels.email_channel import process_gmail_message_id  # noqa: E402
from src.db.session import SessionLocal  # noqa: E402
from src.integrations.gmail_client import _get_credentials  # noqa: E402
from src.utils.logger import get_logger  # noqa: E402

logger = get_logger(__name__)


def main() -> None:
    creds = _get_credentials()
    if creds is None:
        print("Gmail is not configured (missing GMAIL_CLIENT_ID/SECRET/REFRESH_TOKEN). Nothing to do.")
        return

    service = build("gmail", "v1", credentials=creds)
    results = service.users().messages().list(userId="me", q="is:unread label:INBOX", maxResults=20).execute()
    message_ids = [m["id"] for m in results.get("messages", [])]

    if not message_ids:
        print("No new unread messages.")
        return

    db = SessionLocal()
    try:
        for message_id in message_ids:
            process_gmail_message_id(db, message_id)
            service.users().messages().modify(
                userId="me", id=message_id, body={"removeLabelIds": ["UNREAD"]}
            ).execute()
    finally:
        db.close()

    print(f"Processed {len(message_ids)} message(s).")


if __name__ == "__main__":
    main()
