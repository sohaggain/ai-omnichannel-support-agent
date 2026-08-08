# RAG Architecture

## Pipeline

```mermaid
flowchart LR
    Doc[.md / .txt source document] --> Chunk[chunk_text: 220-word windows, 40-word overlap]
    Chunk --> Embed[SentenceTransformer embedding all-MiniLM-L6-v2]
    Embed --> Store[(ChromaDB PersistentClient)]

    Query[Customer question] --> QEmbed[Embed query]
    QEmbed --> Search[Cosine similarity search, top_k=4]
    Store --> Search
    Search --> Threshold{distance <= 0.8?}
    Threshold -->|yes| Context[Included in context]
    Threshold -->|no| Drop[Dropped]
    Context --> LLM[Claude generates grounded answer]
```

## Ingestion (`src/rag/ingest.py`)
- **Chunking**: fixed-size word-count windows (220 words, 40-word overlap)
  — simple, dependency-light, and predictable. Overlap ensures an answer
  spanning a chunk boundary in the source doc is still retrievable.
- **Chunk IDs**: deterministic (`sha256` of source + index + chunk prefix)
  so re-ingesting the same document upserts rather than duplicates.
- **Metadata**: each chunk stores `source` (filename) and `category`, used
  for citation display and could be extended for metadata-filtered search.

## Embeddings
`sentence-transformers/all-MiniLM-L6-v2` (configurable via
`EMBEDDING_MODEL`), run locally via ChromaDB's
`SentenceTransformerEmbeddingFunction` — no external embedding API call or
per-query cost. Trade-off: lower embedding quality than a large hosted
embedding model; acceptable for FAQ-style short-document retrieval, worth
revisiting (e.g. `text-embedding-3-large` via OpenAI, or a larger local
model) if retrieval quality proves insufficient on your real corpus.

## Vector database
ChromaDB in `PersistentClient` (local disk) mode, single collection
(`support_knowledge_base`), cosine similarity space. See
`docs/deployment.md` for multi-instance considerations.

## Retrieval (`src/rag/retriever.py`)
- Top-4 nearest chunks per query by default (`top_k=4`).
- Chunks with cosine distance > `0.8` are dropped — this threshold is an
  intentional guardrail against presenting a weak/irrelevant match as if
  it were a confident answer. It is empirically set, not derived from a
  formal study; tune it against your own corpus and query distribution.

## Reranking
Not implemented in this version — retrieval relies solely on the initial
similarity search. For a larger knowledge base with more ambiguous
queries, adding a cross-encoder reranking step (e.g.
`cross-encoder/ms-marco-MiniLM-L-6-v2`) over the top-N candidates before
truncating to top-4 would likely improve precision.

## Generation
The formatted context (`format_context()`) is returned to Claude as a
`tool_result` for the `search_knowledge_base` tool call — Claude then
composes the final customer-facing answer, instructed by the system prompt
to ground claims in that context and be honest when nothing relevant was
found.

## Citations
`sources` (the list of source filenames used) is threaded through
`AgentReply.sources` and returned to the website widget response — the
demo widget can display "Based on: faq.md" style citations. WhatsApp/
Messenger/Email replies are plain text without inline citation UI (a
reasonable channel constraint), but the sources are still recorded on the
`Message`/tool-result records for audit purposes.

## Known limitations
- No PDF/DOCX ingestion — only `.md`/`.txt` today. Extend
  `ingest_directory()` with a PDF text-extraction step (see the `pdf`
  skill pattern used elsewhere in this portfolio) if your knowledge base
  includes PDFs.
- No incremental re-embedding pipeline / scheduled re-ingestion — running
  `scripts/seed_kb.py` again is currently a manual step after KB content
  changes.
