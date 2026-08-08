# Contributing

This is a portfolio/reference project, but is structured to accept
contributions like any professional open-source repo.

## Development setup
See `docs/setup.md`.

## Before opening a PR
1. `ruff check src tests scripts alembic` — must pass clean.
2. `pytest tests/ -v` — all tests must pass.
3. If you added a new channel, tool, or integration, add corresponding
   unit/integration tests and update the relevant `docs/*.md` file.
4. If you changed the database schema, add a new Alembic migration
   (`alembic revision -m "description"`) rather than editing the existing
   one.

## Commit style
Conventional, descriptive commit messages (e.g. `feat: add Instagram DM channel adapter`,
`fix: handle empty WhatsApp media messages gracefully`).

## Code style
- Type hints on all function signatures.
- Docstrings on modules and non-trivial functions explaining *why*, not
  just *what*.
- No secrets, hardcoded credentials, or real customer data in commits.
