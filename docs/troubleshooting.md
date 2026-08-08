# Troubleshooting

## "ANTHROPIC_API_KEY is not configured" error
The orchestrator raises this at first use, not at startup, so the app can
still serve `/health` without an API key. Set `ANTHROPIC_API_KEY` in `.env`.

## WhatsApp/Messenger webhook returns 403
The `X-Hub-Signature-256` signature didn't match. Common causes:
- `WHATSAPP_APP_SECRET` / `MESSENGER_APP_SECRET` doesn't match the app
  secret shown in the Meta developer dashboard.
- A reverse proxy is modifying the request body before it reaches FastAPI
  (e.g. re-encoding JSON) — the signature is computed over the *raw* body,
  so any byte-level modification breaks verification. Ensure your
  proxy/gateway forwards the body unmodified.

## Webhook verification (`GET` handshake) fails
`hub.verify_token` in Meta's dashboard must exactly match
`WHATSAPP_VERIFY_TOKEN` / `MESSENGER_VERIFY_TOKEN` in your `.env`.

## Gmail: `_get_credentials()` returns None / emails aren't processed
Confirm all three of `GMAIL_CLIENT_ID`, `GMAIL_CLIENT_SECRET`,
`GMAIL_REFRESH_TOKEN` are set — `send_reply`/`process_gmail_message_id`
silently no-op (with a warning log) if any are missing, by design, so the
rest of the system keeps working without email configured.

## Duplicate replies / messages processed twice
Check that `provider_message_id` is being populated by the channel
adapter — the unique constraint on `messages.provider_message_id` is what
prevents double-processing on webhook retries. If you're testing with
synthetic payloads, make sure each test message has a unique ID.

## Knowledge base answers seem generic or say "No relevant articles found"
- Confirm you ran `python scripts/seed_kb.py` after adding documents to
  `data/sample_kb/` (or your own KB directory).
- Check `CHROMA_PERSIST_DIR` points to the same path the app is reading
  from — a common mistake is seeding with a relative path from one working
  directory and running the app from another.
- The retrieval distance threshold (`MAX_DISTANCE = 0.8` in
  `src/rag/retriever.py`) may be filtering out weak matches; this is
  intentional (see `docs/security.md` re: hallucination prevention) but
  can be tuned if it's too strict for your corpus.

## Slack escalation messages aren't appearing
- Confirm `SLACK_BOT_TOKEN` is set and the bot has been invited to
  `SLACK_ESCALATION_CHANNEL` (`/invite @your-bot-name` in that channel).
- Check the bot has the `chat:write` scope.

## Tests fail with "email-validator is not installed"
`pydantic[email]` / `email-validator` is required for `EmailStr` fields
and is pinned in `requirements.txt` — run `pip install -r requirements.txt`
again if you installed dependencies piecemeal.

## `alembic upgrade head` fails to connect
Confirm `DATABASE_URL` in `.env` points at a running Postgres instance
(`docker-compose up -d postgres` starts one on `localhost:5432` with the
default credentials in `.env.example`).

## High Anthropic API cost / slow responses
See `docs/cost-analysis.md` — check `MAX_HISTORY_MESSAGES` and
`MAX_TOOL_ITERATIONS` in `src/agent/orchestrator.py`, which directly bound
token usage per turn.
