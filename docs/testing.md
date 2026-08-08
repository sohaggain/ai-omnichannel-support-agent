# Testing

## Strategy

| Level | What's covered | Location |
|---|---|---|
| Unit | RAG chunking/formatting, webhook signature verification, rate limiter, CRM service (contact dedup, ticket creation) | `tests/unit/` |
| Integration | FastAPI endpoints (`/health`, `/channels/website/chat`) with a real (in-memory SQLite) DB wired through `dependency_overrides` | `tests/integration/` |
| E2E (planned) | Full webhook -> AI tool loop -> reply round-trip against a live-but-sandboxed Claude call | `tests/e2e/` (scaffolded, empty by default — requires a real `ANTHROPIC_API_KEY` and is excluded from CI to avoid nondeterministic/costly runs) |

## Running the suite

```bash
pytest tests/ -v
pytest tests/ -v --cov=src --cov-report=term-missing   # with coverage
pytest tests/unit -v                                     # unit only
pytest tests/integration -v                               # integration only
```

Tests never require live external credentials:
- Database: in-memory SQLite (`tests/conftest.py`), not the Postgres
  configured for the running app.
- Anthropic: `ANTHROPIC_API_KEY` is set to a dummy value in `conftest.py`;
  tests that exercise the orchestrator mock `handle_customer_message`
  directly rather than calling the real Claude API (see
  `tests/integration/test_website_channel.py`).
- Slack/WhatsApp/Messenger/Gmail: not called in the test suite; the
  integration clients are exercised in isolation are not part of the
  default `pytest` run, since they require live provider credentials.

## What's intentionally NOT covered by automated tests (yet)

Being honest about current gaps rather than overstating coverage:
- No test exercises a real Claude tool-calling round trip end-to-end
  (would require a real API key and incur cost/latency/nondeterminism on
  every CI run). Recommended approach for teams adopting this: a small,
  separate `tests/e2e/` suite gated behind a manual workflow_dispatch in
  CI, not the default push/PR pipeline.
- No load/performance testing is included.
- No test verifies the actual Gmail OAuth2 refresh flow (would require a
  live Google account) — `gmail_client.py` is structured so `_get_credentials()`
  can be mocked for future unit tests of `send_reply`/`parse_inbound_payload`.

## AI-specific evaluation (recommended, not yet automated)

For a production deployment, add an evaluation set of representative
customer questions with expected tool usage (e.g. "should call
`search_knowledge_base`, should NOT call `escalate_to_human`") and grade
Claude's actual tool choices against it. This is deliberately out of scope
for this reference implementation's default test suite but is a natural
`tests/e2e/test_agent_eval.py` addition — see "Future Improvements" in the
README.

## Linting

```bash
ruff check src tests scripts alembic
```

CI runs both `ruff check` and `pytest` on every push/PR (see
`.github/workflows/ci.yml`), plus a Docker build sanity check.
