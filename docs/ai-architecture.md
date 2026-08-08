# AI Architecture

## Model
Anthropic Claude (`ANTHROPIC_MODEL`, default `claude-sonnet-5`), called via
the official `anthropic` Python SDK's tool-calling ("tool use") API.

## Prompt strategy
- **System prompt** (`prompts/system_prompt.txt`): defines the agent's
  role, tool-usage rules, tone, and hard boundaries (no fabricated policy,
  no requesting sensitive credentials, no direct refunds/order changes).
- **Guardrail addendum** (`prompts/agent_prompt.txt`): per-turn behavioral
  rules layered on top (e.g. proactively offer human handoff after
  repeated unresolved turns). Kept as a separate file so it can be tuned
  independently of the core role definition.
- Both are loaded once at import time and concatenated into the `system`
  parameter of every `messages.create()` call.

## Context strategy
- Conversation history is loaded from PostgreSQL, capped at the last 20
  messages (`MAX_HISTORY_MESSAGES`) to bound token usage and latency.
- No long-term "memory" beyond conversation history is implemented; each
  new conversation (post-resolution) starts fresh. See "Future
  Improvements" in the README for a possible customer-profile memory
  layer.

## Tool calling
Three tools are exposed (`src/agent/tools.py`):

| Tool | Purpose | Side effect |
|---|---|---|
| `search_knowledge_base` | RAG lookup against the vector store | none (read-only) |
| `create_support_ticket` | Create a CRM ticket | writes to `tickets` table (+ optional external CRM mirror) |
| `escalate_to_human` | Notify a human via Slack | posts to Slack |

The loop (`_run_tool_loop` in `src/agent/orchestrator.py`) is capped at
`MAX_TOOL_ITERATIONS = 4` per customer turn. Every tool result is fed back
to Claude as a `tool_result` block so the model can decide whether to call
another tool or produce a final answer.

## Structured output
Tool inputs/outputs use Anthropic's native JSON-schema tool definitions
(`TOOL_SCHEMAS`), so tool arguments arrive already parsed and typed rather
than requiring the app to parse free-form model text.

## Memory
Short-term only: the last 20 messages of the current conversation. No
cross-conversation customer memory is implemented in this version.

## RAG
See `docs/rag-architecture.md`.

## Agent logic / guardrails
- **LLM scope containment**: the LLM never directly touches the database,
  Slack API, or any external system — every action goes through a
  narrowly-typed Python function in `src/agent/tools.py` that validates
  its own inputs.
- **Fail-safe defaults**: if the tool loop exhausts its iteration budget
  without reaching a final answer, the conversation is force-escalated to
  a human rather than left unresolved or looping forever.
- **Tool failure isolation**: a single tool execution failure (e.g. Slack
  API down) is caught, logged, and surfaced to the model as an error
  result rather than crashing the whole request — the model can then
  choose to retry, use a different tool, or apologize and ask the customer
  to try again.

## Evaluation
Not automated in this version — see `docs/testing.md` for a recommended
approach (a held-out set of representative questions graded against
expected tool usage, run as a manual/scheduled CI job rather than on every
PR, to avoid nondeterministic/costly test runs).

## Hallucination control
- The system prompt instructs the agent to ground factual claims in
  knowledge base results and to say so honestly when it doesn't have a
  confident answer.
- `src/rag/retriever.py` applies a cosine-distance threshold
  (`MAX_DISTANCE = 0.8`) so weakly related knowledge base chunks are
  dropped before ever reaching the model, rather than being presented as
  if they were a confident match.
