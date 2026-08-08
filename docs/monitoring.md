# Monitoring & Observability

## Logging
Structured logging via `structlog` (`src/utils/logger.py`):
- `APP_ENV=production` → JSON output, suitable for CloudWatch/ELK/any log
  aggregator.
- `APP_ENV=development` → human-readable console output.
- Key structured events already emitted: `contact_created`,
  `ticket_created`, `whatsapp_message_sent`, `messenger_message_sent`,
  `gmail_reply_sent`, `tool_execution_failed`, `duplicate_message_ignored`,
  `tool_loop_max_iterations_reached`, `external_crm_mirror_failed`.

## What to alert on (recommended)
- `tool_execution_failed` rate spike — indicates a downstream integration
  (Slack/CRM/RAG) is degraded.
- `tool_loop_max_iterations_reached` rate — indicates the agent is
  frequently unable to resolve issues within budget; worth reviewing
  knowledge base coverage or prompt tuning.
- `external_crm_mirror_failed` — tickets are being created but not
  reaching the external CRM; needs manual reconciliation (see the
  `workflows/n8n/crm-ticket-reconciliation.json` example workflow).
- Webhook signature verification failures (403 responses on
  `/channels/whatsapp/webhook` or `/channels/messenger/webhook`) — could
  indicate misconfiguration or a spoofing attempt.

## Metrics (not yet instrumented — recommended additions)
This reference implementation logs structured events but does not ship a
metrics/StatsD/Prometheus exporter by default, to keep the dependency
footprint small. Natural next step: wrap the FastAPI app with an
ASGI metrics middleware (e.g. `prometheus-fastapi-instrumentator`) for:
- Request latency per endpoint/channel
- Tool call counts and latency per tool
- Anthropic token usage per turn (see `docs/cost-analysis.md`)
- Escalation rate (escalated conversations / total conversations)

## Tracing
Not included by default. For distributed tracing across
webhook -> orchestrator -> Claude -> tool execution, add OpenTelemetry
instrumentation to `src/main.py` and `src/agent/orchestrator.py`.

## Health checks
`GET /health` is wired into the Docker `HEALTHCHECK` and is a safe target
for load balancer / orchestrator liveness probes — it does not touch the
database or any external API, so it reflects process liveness, not full
dependency health. For a readiness probe that also checks DB
connectivity, extend `/health` to run a lightweight `SELECT 1`.
