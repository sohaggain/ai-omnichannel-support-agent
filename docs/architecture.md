# Architecture

## Overview

The system is a single FastAPI service that normalizes messages from four
customer-facing channels into one internal format, routes them through a
Claude-based AI agent with tool-calling, and persists everything to
PostgreSQL. n8n is an optional, complementary automation layer for
notification/reconciliation workflows — it is not required for the core
loop to function.

```mermaid
flowchart TD
    subgraph Channels
        W[Website Chat Widget]
        WA[WhatsApp Cloud API]
        EM[Gmail]
        MS[Facebook Messenger]
    end

    W -->|POST /channels/website/chat| API
    WA -->|Webhook| API
    EM -->|Pub/Sub push or poll| API
    MS -->|Webhook| API

    API[FastAPI App] --> Normalize[Normalize to InboundMessage]
    Normalize --> Orchestrator[AI Agent Orchestrator]

    Orchestrator -->|tool call| RAG[RAG: search_knowledge_base]
    Orchestrator -->|tool call| CRM[CRM: create_support_ticket]
    Orchestrator -->|tool call| Escalate[escalate_to_human]

    RAG --> Chroma[(ChromaDB Vector Store)]
    CRM --> DB[(PostgreSQL)]
    Escalate --> Slack[Slack Notification]

    Orchestrator --> LLM[Anthropic Claude]
    Orchestrator --> DB

    Orchestrator --> Reply[Reply]
    Reply --> W
    Reply --> WA
    Reply --> EM
    Reply --> MS

    Slack -.optional.-> N8N[n8n: SLA reminders, CRM reconciliation]
    CRM -.optional external mirror.-> ExtCRM[HubSpot / GoHighLevel]
```

## Components

### Channel adapters (`src/channels/`)
Each channel adapter is responsible only for:
1. Verifying the request is authentic (webhook signature checks for
   WhatsApp/Messenger; rate limiting for all channels).
2. Translating the provider's payload into the shared `InboundMessage`
   schema (`src/schemas.py`).
3. Calling `handle_customer_message()` and sending the reply back through
   the provider's send API.

No channel adapter contains AI logic, and the orchestrator never imports a
channel-specific SDK. This separation means adding a fifth channel (e.g.
Instagram DMs) only requires a new adapter file — the agent and RAG/CRM
layers are untouched.

### AI agent orchestrator (`src/agent/orchestrator.py`)
Implements the Claude tool-calling loop:
1. Load recent conversation history from PostgreSQL (bounded to the last
   20 messages to control token cost).
2. Call Claude with the system prompt, tool schemas, and history.
3. If Claude requests a tool call, execute the corresponding deterministic
   Python function (`src/agent/tools.py`), feed the result back, and loop
   (bounded to `MAX_TOOL_ITERATIONS = 4`).
4. If the loop is exhausted without a final answer, the conversation is
   force-escalated to a human rather than left unresolved.

### RAG (`src/rag/`)
Document ingestion (`ingest.py`) chunks source `.md`/`.txt` files into
~220-word overlapping windows and upserts them into a ChromaDB collection
using a local `sentence-transformers` embedding model (no external
embedding API call required). Retrieval (`retriever.py`) applies a cosine
distance threshold so weakly related chunks are dropped rather than passed
to the LLM as if they were confident matches.

### CRM (`src/crm/`)
`CRM_PROVIDER=internal` (default) uses the app's own PostgreSQL
`contacts`/`tickets` tables as the system of record — this makes the
system fully functional with zero external CRM credentials. Setting
`CRM_PROVIDER=hubspot` or `gohighlevel` additionally mirrors new tickets to
the external CRM synchronously at creation time; a failed mirror call is
logged but never blocks or loses the internal ticket (fail-safe write
path).

### Human escalation (Slack)
`escalate_to_human` posts directly to Slack via the Bot Token API — this
call happens synchronously in the tool loop so escalation is never delayed
behind a queue. n8n's `escalation-slack-followup.json` workflow is an
optional layer on top of this for SLA reminders.

## Data flow: a single WhatsApp message

```mermaid
sequenceDiagram
    participant Customer
    participant Meta as WhatsApp Cloud API
    participant App as FastAPI App
    participant Claude
    participant RAG as ChromaDB
    participant DB as PostgreSQL

    Customer->>Meta: "Where's my order?"
    Meta->>App: POST /channels/whatsapp/webhook
    App->>App: verify_meta_signature()
    App->>DB: get_or_create_contact + persist inbound message
    App->>Claude: messages.create(tools=[...], history)
    Claude-->>App: tool_use: search_knowledge_base
    App->>RAG: retrieve("order status")
    RAG-->>App: relevant chunks (or none)
    App->>Claude: tool_result
    Claude-->>App: final text response
    App->>DB: persist outbound message
    App->>Meta: send_text_message(reply)
    Meta->>Customer: reply
```

## Why this architecture

- **Single backend, many channels**: keeps business logic (AI agent, RAG,
  CRM) in one place instead of duplicating it across n8n workflows per
  channel, which is harder to test and version.
- **Deterministic tool boundary**: the LLM decides *what* to do, not *how*
  it's executed — every side effect is ordinary, testable Python.
- **Fail-safe CRM writes**: an internal ticket is never lost because an
  external CRM API call failed.
- **Idempotency**: `provider_message_id` has a unique DB constraint, so
  webhook retries (which all three providers do) don't create duplicate
  tickets or double-send replies.
