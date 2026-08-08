# Setup Guide

## Prerequisites

- Python 3.12+
- PostgreSQL 16+ (or use `docker-compose up postgres`)
- An Anthropic API key
- (Optional, per channel) WhatsApp Cloud API app, Facebook Messenger app,
  Google Cloud project with Gmail API enabled, Slack app with a bot token

## 1. Clone and install

```bash
git clone <your-repo-url>
cd ai-omnichannel-support-agent
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

## 2. Configure environment

```bash
cp .env.example .env
```

At minimum, set:
- `ANTHROPIC_API_KEY`
- `DATABASE_URL` (or run `docker-compose up postgres` and use the default)
- `SECRET_KEY` (any random 32+ character string)

Every other variable is optional — the app runs with only Anthropic +
Postgres configured; unconfigured channels/integrations log a warning and
no-op rather than failing.

## 3. Start PostgreSQL

```bash
docker-compose up -d postgres
```

## 4. Run database migrations

```bash
alembic upgrade head
```

## 5. Seed the knowledge base

```bash
python scripts/seed_kb.py
```

This ingests `data/sample_kb/faq.md` into the local ChromaDB vector store
at `./data/vectorstore`. Replace/add your own `.md`/`.txt` files in
`data/sample_kb/` (or point `--dir` elsewhere) with real product/policy
docs before going live.

## 6. Run the API

```bash
uvicorn src.main:app --reload
```

Visit `http://localhost:8000/docs` for interactive OpenAPI/Swagger docs.

## 7. Test the website channel

```bash
curl -X POST http://localhost:8000/channels/website/chat \
  -H "Content-Type: application/json" \
  -d '{"session_id": "test-1", "message": "What is your return policy?"}'
```

## Configuring each channel (optional)

### WhatsApp Cloud API
1. Create a Meta app with the WhatsApp product enabled.
2. Set `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_ACCESS_TOKEN`, `WHATSAPP_APP_SECRET`.
3. Set `WHATSAPP_VERIFY_TOKEN` to any string you choose.
4. In the Meta app dashboard, configure the webhook URL as
   `https://<your-domain>/channels/whatsapp/webhook` and use the same
   verify token.

### Facebook Messenger
1. Add the Messenger product to your Meta app, connect a Page.
2. Set `MESSENGER_PAGE_ACCESS_TOKEN`, `MESSENGER_APP_SECRET`, `MESSENGER_VERIFY_TOKEN`.
3. Configure the webhook URL as `https://<your-domain>/channels/messenger/webhook`.

### Gmail
1. In Google Cloud Console, enable the Gmail API and create OAuth2 credentials.
2. Complete the OAuth2 consent flow once (out of band) to obtain a refresh
   token scoped to `gmail.send` and `gmail.readonly`; set
   `GMAIL_CLIENT_ID`, `GMAIL_CLIENT_SECRET`, `GMAIL_REFRESH_TOKEN`.
3. Either:
   - **Simplest**: run `python scripts/poll_gmail.py` on a schedule (cron/
     Task Scheduler) to poll for unread mail, or
   - **Production**: set up Cloud Pub/Sub + `users.watch()` and point the
     push subscription at `/channels/email/webhook/pubsub`.

### Slack (human escalation)
1. Create a Slack app, add the `chat:write` bot scope, install it to your workspace.
2. Set `SLACK_BOT_TOKEN` and `SLACK_ESCALATION_CHANNEL` (invite the bot to that channel).

### External CRM (optional)
By default `CRM_PROVIDER=internal` — no setup required. To mirror tickets
to HubSpot or GoHighLevel, set `CRM_PROVIDER` accordingly and provide
`HUBSPOT_ACCESS_TOKEN` or `GOHIGHLEVEL_API_KEY`.

## Running tests

```bash
pytest tests/ -v --cov=src --cov-report=term-missing
```

Tests use an in-memory SQLite database and mock external API calls — no
live credentials are required to run the suite.
