# Cost Considerations

Numbers below are structural/estimation guidance, not measured production
figures (this system has not yet been deployed with real traffic — see
"Project Maturity Level" in the README). Always verify against current
provider pricing pages before budgeting.

## LLM cost drivers
Every customer turn costs roughly:
- **Input tokens**: system prompt (~350 tokens) + guardrail prompt (~80
  tokens) + tool schemas (~250 tokens) + up to 20 history messages + any
  RAG context returned by a `search_knowledge_base` tool call.
- **Output tokens**: the model's reply (typically short, capped implicitly
  by `max_tokens=1024` per call) plus any tool-call JSON.
- **Multiple round-trips**: a turn that triggers 1-2 tool calls means 2-3
  separate `messages.create()` calls, each re-sending the growing
  conversation as input tokens (this is how the tool-calling protocol
  works) — the loop cap (`MAX_TOOL_ITERATIONS = 4`) bounds the worst case.

**Cost levers already built in:**
- `MAX_HISTORY_MESSAGES = 20` bounds how much history is resent every turn.
- `MAX_TOOL_ITERATIONS = 4` bounds worst-case round-trips per turn.
- RAG retrieval threshold (`MAX_DISTANCE`) avoids stuffing irrelevant
  context into the prompt.

To estimate your own cost: `(avg input tokens + avg output tokens) x
your model's per-token price x expected monthly conversation volume x avg
turns per conversation`. Check current Claude pricing at
https://www.anthropic.com/pricing before calculating.

## Embedding cost
`sentence-transformers` runs locally (no per-call API cost) — the only
"cost" is compute at ingestion time and query time, which is negligible
for a small-to-medium knowledge base on standard compute.

## Infrastructure costs
- PostgreSQL: managed instance cost scales with storage + compute tier
  chosen (varies by provider).
- Compute (API containers): scales with instance size/replica count.
- Vector store: negligible if self-hosted on local/EFS disk; a managed
  vector DB (Pinecone/Qdrant Cloud) would add its own pricing tier if
  adopted instead.

## Third-party API costs
- **WhatsApp Cloud API**: Meta charges per conversation (categories:
  marketing/utility/service) after a free tier — service conversations
  (customer-initiated support) are typically the cheapest category. Check
  current Meta pricing.
- **Slack, Gmail**: no per-message cost within normal API usage tiers for
  a support-volume workload; watch for Google Workspace API quota limits
  at high volume.
- **n8n**: free if self-hosted; usage-based/tiered if using n8n Cloud.
- **HubSpot/GoHighLevel** (optional): per your existing subscription tier
  — this integration doesn't add incremental API cost beyond normal usage.

## Monitoring cost in production (recommended, not automated in this version)
Log `usage.input_tokens` / `usage.output_tokens` from each Claude response
(available on `response.usage`) and aggregate per day/channel to catch
cost anomalies — not currently wired into `src/utils/logger.py` calls but
straightforward to add in `orchestrator.py`'s tool loop as a follow-up.
