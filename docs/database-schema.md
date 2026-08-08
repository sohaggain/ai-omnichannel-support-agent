# Database Schema

## Entity-relationship diagram

```mermaid
erDiagram
    CONTACTS ||--o{ CONVERSATIONS : has
    CONTACTS ||--o{ TICKETS : has
    CONVERSATIONS ||--o{ MESSAGES : contains
    CONVERSATIONS ||--o{ ESCALATION_EVENTS : triggers
    CONVERSATIONS ||--o{ TICKETS : "optionally linked to"

    CONTACTS {
        string id PK
        enum channel
        string external_id
        string display_name
        string email
        datetime created_at
    }

    CONVERSATIONS {
        string id PK
        string contact_id FK
        enum channel
        boolean is_escalated
        datetime created_at
        datetime updated_at
    }

    MESSAGES {
        string id PK
        string conversation_id FK
        enum direction "inbound | outbound"
        enum sender "customer | ai_agent | human_agent"
        text content
        string provider_message_id UK
        text tool_calls
        datetime created_at
    }

    TICKETS {
        string id PK
        string contact_id FK
        string conversation_id FK
        string subject
        enum status
        text summary
        string external_crm_id
        datetime created_at
        datetime updated_at
    }

    ESCALATION_EVENTS {
        string id PK
        string conversation_id FK
        text reason
        string slack_message_ts
        datetime created_at
    }
```

## Table notes

### `contacts`
Deduplicated per `(channel, external_id)` — a WhatsApp phone number and an
email address for the same real-world person are, deliberately, two
separate `Contact` rows in this version (no cross-channel identity
resolution). See "Future Improvements" in the README for a possible
unification approach (e.g. matching on verified email).

### `conversations`
A contact can have multiple conversations over time; the orchestrator
reuses the most recent non-escalated conversation for a contact
(`_get_or_create_conversation`) so a new conversation is naturally started
after an escalation resolves.

### `messages`
`provider_message_id` has a **unique constraint** — this is the mechanism
that makes webhook retries idempotent. `tool_calls` is a free-form text
column reserved for future structured audit logging of which tools fired
on a given turn (not currently populated, to keep the write path simple —
tool activity is currently observable via structured logs instead).

### `tickets`
`external_crm_id` is null when `CRM_PROVIDER=internal` (the default) and
populated once the ticket is successfully mirrored to an external CRM.

### `escalation_events`
Written every time `escalate_to_human` fires (`src/agent/tools.py`),
recording the reason and the Slack message `ts` (if Slack posting
succeeded) for audit purposes.

## Indexes
- `uq_contact_channel_external_id` — unique, backs the contact dedup logic.
- `ix_conversation_contact_channel` — speeds up "find this contact's active conversation."
- `ix_message_conversation_created` — speeds up loading recent conversation history.
- Unique constraint on `messages.provider_message_id` — idempotency.

## Migrations
Managed via Alembic (`alembic/versions/0001_initial_schema.py`). Run
`alembic upgrade head` to apply; see `docs/setup.md`.
