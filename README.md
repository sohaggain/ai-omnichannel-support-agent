# AI Omnichannel Support Agent

![Python](https://img.shields.io/badge/Python-3.12-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688)
![Anthropic Claude](https://img.shields.io/badge/AI-Claude-6B4FBB)
![Docker](https://img.shields.io/badge/Docker-ready-2496ED)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1)
![License](https://img.shields.io/badge/License-MIT-green)

An AI-powered customer support system that unifies **website chat,
WhatsApp, email, and Facebook Messenger** into a single Claude-based agent
— backed by a RAG knowledge base, a built-in CRM (with optional
HubSpot/GoHighLevel mirroring), and Slack-based human escalation.

## Table of Contents
- [Project Overview](#project-overview)
- [Business Problem](#business-problem)
- [Solution](#solution)
- [Key Features](#key-features)
- [Use Cases](#use-cases)
- [System Architecture](#system-architecture)
- [Workflow](#workflow)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Installation](#installation)
- [Environment Variables](#environment-variables)
- [API Documentation](#api-documentation)
- [Automation Workflow (n8n)](#automation-workflow-n8n)
- [AI Architecture](#ai-architecture)
- [RAG Architecture](#rag-architecture)
- [Database Design](#database-design)
- [Screenshots](#screenshots)
- [Demo Video](#demo-video)
- [Live Demo](#live-demo)
- [Testing](#testing)
- [Security](#security)
- [Error Handling](#error-handling)
- [Monitoring & Observability](#monitoring--observability)
- [Cost Considerations](#cost-considerations)
- [Limitations](#limitations)
- [Future Improvements](#future-improvements)
- [Troubleshooting](#troubleshooting)
- [Author](#author)
- [License](#license)

## Project Overview
Most small-and-mid-size businesses run customer support across several
disconnected channels — a website chat widget, a WhatsApp Business number,
a shared support inbox, and a Facebook Page — each requiring separate
tooling and manual triage. This project is a single backend service that
normalizes all four channels into one AI agent, so the same knowledge
base, ticketing logic, and escalation rules apply everywhere, instead of
maintaining four separate bots or four sets of manual processes.

## Business Problem
Support teams lose time context-switching between channels, answer the
same FAQs repeatedly, and often escalate issues to a human that a
knowledge base could have resolved instantly — while genuinely urgent
issues (angry customers, billing disputes) can get stuck in a queue
alongside routine questions.

## Solution
A Claude-based AI agent, exposed identically to all four channels, that:
1. Answers factual questions by retrieving grounded context from a RAG
   knowledge base (not by improvising).
2. Creates a CRM ticket when a human/back-office action is genuinely
   needed (refunds, order lookups, account changes).
3. Escalates to a human via Slack immediately when the customer is upset,
   the issue is sensitive, or the agent isn't confident — rather than
   guessing.

## Key Features
- **Four channels, one brain**: website widget, WhatsApp, Gmail, Messenger.
- **RAG-grounded answers** with source citations, using a local
  ChromaDB + sentence-transformers pipeline (no per-query embedding cost).
- **Deterministic tool boundary**: the LLM decides *what* to do; every
  side effect (ticket creation, Slack post, CRM write) is ordinary, typed,
  tested Python — never a raw LLM action.
- **Fail-safe CRM writes**: internal tickets are never lost even if an
  external CRM mirror call fails.
- **Idempotent webhook processing**: retried webhook deliveries never
  create duplicate tickets or double-send replies.
- **Signed webhook verification** for WhatsApp and Messenger.
- **Human-in-the-loop escalation** with a persisted audit trail.
- **Bounded AI agency**: hard cap on tool-calling iterations per turn;
  unresolved conversations are force-escalated rather than looping.

## Use Cases
- An e-commerce store answering shipping/returns/warranty questions 24/7
  across WhatsApp and their website, while routing damaged-order reports
  straight into a ticket.
- A SaaS company triaging account-access questions from email and
  escalating billing disputes to a human immediately.
- Any business wanting one shared knowledge base and escalation policy
  enforced consistently across every channel their customers use.

## System Architecture
See [`docs/architecture.md`](docs/architecture.md) for full diagrams. High level:

```mermaid
flowchart TD
    W[Website Widget] --> API[FastAPI App]
    WA[WhatsApp] --> API
    EM[Gmail] --> API
    MS[Messenger] --> API
    API --> Agent[Claude Tool-Calling Agent]
    Agent --> RAG[(ChromaDB Knowledge Base)]
    Agent --> DB[(PostgreSQL: contacts, tickets, messages)]
    Agent --> Slack[Slack Escalation]
    Agent --> LLM[Anthropic Claude]
```

## Workflow
Customer message → channel adapter normalizes + authenticates it → AI
agent loads conversation history → Claude decides whether to search the
knowledge base, create a ticket, escalate, or answer directly → reply is
persisted and sent back through the originating channel.

## Detailed Workflow
See [`docs/architecture.md`](docs/architecture.md) for the full sequence
diagram of a single WhatsApp message end-to-end.

## Tech Stack

| Category | Technologies |
|---|---|
| Language | Python 3.12 |
| Backend | FastAPI, Pydantic, SQLAlchemy, Alembic |
| AI | Anthropic Claude (tool calling) |
| AI Engineering | RAG, ChromaDB, sentence-transformers |
| Automation | n8n (optional: SLA reminders, CRM reconciliation) |
| Database | PostgreSQL |
| Integrations | WhatsApp Cloud API, Facebook Messenger, Gmail API, Slack API, HubSpot/GoHighLevel (optional) |
| DevOps | Docker, docker-compose, GitHub Actions CI |
| Security | HMAC webhook signature verification, Pydantic input validation, rate limiting |
| Testing | pytest, pytest-cov, ruff |

## Project Structure
```text
ai-omnichannel-support-agent/
├── src/
│   ├── channels/       # Website, WhatsApp, Messenger, Email adapters
│   ├── agent/          # Claude tool-calling orchestrator + tool implementations
│   ├── rag/             # Ingestion, retrieval, vector store wrapper
│   ├── crm/             # Internal CRM service (+ optional external mirroring)
│   ├── integrations/    # Slack, WhatsApp, Messenger, Gmail, HubSpot, GHL clients
│   ├── db/               # SQLAlchemy models + session
│   ├── utils/            # Logging, security (signatures, rate limiting)
│   ├── config.py
│   ├── schemas.py
│   └── main.py           # FastAPI app entrypoint
├── prompts/               # System + guardrail prompts (versioned separately from code)
├── alembic/                # DB migrations
├── data/sample_kb/          # Sample FAQ knowledge base doc
├── workflows/n8n/            # Example n8n workflows (no credentials)
├── tests/unit, tests/integration
├── docs/                       # Full documentation set (see Table of Contents)
├── docker/Dockerfile, docker-compose.yml
└── .github/workflows/ci.yml
```

## Installation
Full step-by-step guide: [`docs/setup.md`](docs/setup.md). Quick start:

```bash
cp .env.example .env          # fill in ANTHROPIC_API_KEY at minimum
docker-compose up -d postgres
pip install -r requirements.txt
alembic upgrade head
python scripts/seed_kb.py
uvicorn src.main:app --reload
```

## Prerequisites
- Python 3.12+, PostgreSQL 16+ (or Docker)
- Anthropic API key
- Optional: WhatsApp Cloud API app, Meta Messenger app, Google Cloud
  project (Gmail API), Slack app, HubSpot/GoHighLevel account

## Environment Variables
See [`.env.example`](.env.example) for the full list with inline comments.
Every channel/integration beyond Anthropic + PostgreSQL is optional — the
app runs and logs a clear warning for any unconfigured integration rather
than failing.

## Configuration
Centralized in [`src/config.py`](src/config.py) via `pydantic-settings`,
loaded once and cached (`get_settings()`).

## API Documentation
Full reference: [`docs/api.md`](docs/api.md). Interactive Swagger UI at
`/docs` when the app is running.

## Automation Workflow (n8n)
n8n is an **optional, complementary** layer — the core AI agent loop
(tool calling, RAG, CRM, Slack escalation) runs entirely inside the
FastAPI app and does not require n8n. Two example workflows are included
in [`workflows/n8n/`](workflows/n8n/) (exported without credentials):
- `escalation-slack-followup.json` — priority routing + 15-minute SLA
  reminder for unresolved WhatsApp escalations.
- `crm-ticket-reconciliation.json` — nightly backfill of tickets missing
  an external CRM mirror (useful if you enable HubSpot/GHL after tickets
  already exist).

## AI Architecture
Full detail: [`docs/ai-architecture.md`](docs/ai-architecture.md). The
agent uses Claude's native tool-calling with three tools
(`search_knowledge_base`, `create_support_ticket`, `escalate_to_human`),
each backed by deterministic, tested Python — the LLM never writes
directly to the CRM or Slack.

## RAG Architecture
Full detail: [`docs/rag-architecture.md`](docs/rag-architecture.md).
Local chunking (220-word windows, 40-word overlap) → local embeddings
(`sentence-transformers`) → ChromaDB → distance-thresholded retrieval
(chunks with cosine distance > 0.8 are dropped rather than passed to the
model as a confident match).

## Agent Architecture
- **Roles**: a single generalist support agent (not a multi-agent system)
  — appropriate for this project's scope; see "Future Improvements" for a
  possible specialist-agent split.
- **Tools**: `search_knowledge_base`, `create_support_ticket`, `escalate_to_human`.
- **State**: conversation history in PostgreSQL, capped at 20 messages per turn.
- **Planning/execution**: a bounded tool-calling loop (max 4 iterations).
- **Human approval**: escalation is agent-initiated based on explicit
  triggers (customer request, repeated unresolved turns, sensitivity) —
  there is no separate human-approval gate before a ticket is created,
  since ticket creation itself is a low-risk, reversible action.

## Database Design
Full schema + ER diagram: [`docs/database-schema.md`](docs/database-schema.md).

## Screenshots
_No screenshots have been captured yet._ Recommended shots to capture once
the app is running against real channel credentials:
```text
docs/screenshots/01-website-widget-chat.png
docs/screenshots/02-swagger-api-docs.png
docs/screenshots/03-whatsapp-conversation.png
docs/screenshots/04-slack-escalation-notification.png
docs/screenshots/05-postgres-tickets-table.png
docs/screenshots/06-ci-pipeline-passing.png
```

## Demo Video
Demo video will be added after implementation.

**Planned script** (target ~3 minutes for this flagship-tier project):
- 0:00–0:20 — Problem: four disconnected support channels
- 0:20–0:40 — Architecture walkthrough (this README's diagram)
- 0:40–2:00 — Live demo: website chat RAG answer → WhatsApp ticket
  creation → forced escalation → Slack notification
- 2:00–2:30 — Tech stack + engineering decisions (fail-safe CRM writes,
  idempotency, bounded tool loop)
- 2:30–3:00 — Business value: one shared knowledge base and escalation
  policy across every channel

## Live Demo
Not publicly deployed yet.

## Testing
Full detail: [`docs/testing.md`](docs/testing.md).
```bash
pytest tests/ -v --cov=src --cov-report=term-missing
ruff check src tests scripts alembic
```
23 unit + integration tests passing; DB tests run against in-memory
SQLite so the suite has zero external dependencies.

## Security
Full detail: [`docs/security.md`](docs/security.md). Highlights: HMAC
webhook signature verification (WhatsApp/Messenger), Pydantic input
validation everywhere, per-sender rate limiting, no secrets in code or
logs, deterministic (non-LLM) side effects, bounded agent tool-calling
loop to prevent excessive agency.

## Error Handling
- Tool execution failures are caught, logged, and surfaced to the model
  as an error result rather than crashing the request.
- External CRM mirror failures never lose the internal ticket
  (fail-safe write path).
- Webhook handlers always return 200 quickly to providers even when a
  downstream step fails, per WhatsApp/Messenger's delivery-reliability
  requirements — failures are logged, not silently swallowed.
- Idempotency via a unique constraint on `provider_message_id` prevents
  duplicate processing on webhook retries.
- `tenacity`-based retry with exponential backoff on outbound Slack/
  WhatsApp/Messenger API calls.

## Monitoring & Observability
Full detail: [`docs/monitoring.md`](docs/monitoring.md). Structured JSON
logging via `structlog` in production; recommended metrics/tracing
additions documented for teams taking this to real production scale.

## Performance
No load testing has been performed on this reference implementation.
Structural bounds that protect latency/cost are documented in
[`docs/cost-analysis.md`](docs/cost-analysis.md) (history cap, tool-loop
cap, RAG relevance threshold).

## Cost Considerations
Full detail: [`docs/cost-analysis.md`](docs/cost-analysis.md). No cost
estimates are stated as measured production figures — this project has
not yet run at scale with real traffic.

## Limitations
- No cross-channel identity resolution (the same person on WhatsApp and
  email is currently two separate `Contact` records).
- No PDF/DOCX knowledge base ingestion — `.md`/`.txt` only today.
- No automated AI evaluation harness (recommended approach documented in
  `docs/testing.md`, not yet implemented).
- Gmail integration favors simplicity (polling script) over the full
  production Pub/Sub push pattern, though both paths are implemented.
- Single-agent design — not a multi-agent system — appropriate for this
  project's scope but worth revisiting at much higher support volume/complexity.
- No load/performance testing has been performed.

## Future Improvements
- Cross-channel customer identity resolution (e.g. verified-email matching).
- PDF/DOCX knowledge base ingestion.
- Automated AI evaluation suite (expected tool-usage grading per test case).
- Prometheus metrics + OpenTelemetry tracing.
- A lightweight authenticated internal API for human agents to view/reply
  to escalated conversations directly (currently Slack-only).
- Reranking step in the RAG pipeline for larger knowledge bases.

## Troubleshooting
Full guide: [`docs/troubleshooting.md`](docs/troubleshooting.md).

## Author

**Sohag Gain**
AI Automation Engineer | AI Agent Engineer | AI Solutions Builder | Entrepreneur

- Website: [sohaggain.com](https://sohaggain.com)
- GitHub: [github.com/sohaggain](https://github.com/sohaggain)
- LinkedIn: [linkedin.com/in/sohaggain](https://www.linkedin.com/in/sohaggain/)

## License
MIT — see [LICENSE](LICENSE). Free to use, modify, and build upon with attribution.
