# Deployment

## Local / Docker Compose (recommended for evaluation & demos)

```bash
cp .env.example .env   # fill in ANTHROPIC_API_KEY at minimum
docker-compose up -d --build
docker-compose exec api alembic upgrade head
docker-compose exec api python scripts/seed_kb.py
```

The API is now available at `http://localhost:8000`.

## Production considerations

This reference implementation ships with a single `api` service +
`postgres` in `docker-compose.yml`, suitable for a small-to-medium
deployment. For a larger production footprint:

### Compute
- Run the FastAPI app as a container behind a load balancer (e.g. AWS
  ECS/Fargate, or any container platform). The app is stateless aside from
  the DB/vector store, so it horizontally scales by adding replicas.
- Use `--workers` with `uvicorn` (or a process manager like `gunicorn`
  with the `uvicorn.workers.UvicornWorker` class) to use multiple cores
  per instance.

### Database
- Use a managed PostgreSQL instance (e.g. AWS RDS) rather than the
  Docker Compose Postgres container.
- Run `alembic upgrade head` as a release-time migration step, not inside
  the app's startup path, so migrations are explicit and auditable.

### Vector store
- ChromaDB's `PersistentClient` writes to local disk
  (`CHROMA_PERSIST_DIR`). For multi-instance deployments, either:
  - mount a shared network volume all instances can read (read-heavy,
    infrequent-write workload — acceptable for a KB that's updated
    occasionally), or
  - run Chroma in client/server mode against a dedicated Chroma server, or
  - swap in a managed vector DB (Pinecone, Qdrant Cloud) by replacing
    `src/rag/vectorstore.py` — the rest of the RAG layer is unaffected.

### Rate limiting
- The in-process `SlidingWindowRateLimiter` does not coordinate across
  instances. For multi-instance deployments, back it with Redis
  (`REDIS_URL` is already provisioned in settings for this purpose).

### Secrets
- Do not deploy with `.env` files in production images. Use your
  platform's secrets manager (AWS Secrets Manager / SSM Parameter Store,
  etc.) and inject as environment variables at container start.

### Observability
- `LOG_LEVEL=INFO` and `APP_ENV=production` switch `structlog` to JSON
  output (`src/utils/logger.py`), suitable for shipping to CloudWatch
  Logs / any log aggregator.
- Add a tracing/APM integration (e.g. OpenTelemetry) if you need
  distributed tracing across the channel webhook -> Claude -> tool call
  path — not included by default to keep the reference implementation
  dependency-light.

### Health checks
- `GET /health` is wired into the Docker `HEALTHCHECK` directive and is
  suitable for load balancer / orchestrator liveness checks.

## Example AWS deployment shape (illustrative, not provisioned by this repo)

```mermaid
flowchart LR
    Meta[WhatsApp/Messenger Webhooks] --> ALB[Application Load Balancer]
    Widget[Website Widget] --> ALB
    ALB --> ECS[ECS Fargate: FastAPI containers]
    ECS --> RDS[(RDS PostgreSQL)]
    ECS --> EFS[(EFS: Chroma vector store)]
    ECS --> Secrets[Secrets Manager]
    ECS --> CW[CloudWatch Logs]
```

No AWS infrastructure-as-code is included in this repository — the above
is a recommended target shape, not a claim that this is already deployed.

## Rollback
- Standard blue/green or rolling deployment via your container platform.
- Alembic migrations in this project are additive-only in the initial
  schema; if you add destructive migrations later, always pair them with a
  tested `downgrade()` path (already scaffolded per-migration).
