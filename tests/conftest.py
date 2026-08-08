"""
Shared pytest fixtures.

Tests run against an in-memory SQLite database rather than Postgres, so
the suite has zero external dependencies. SQLite supports enough of
SQLAlchemy's feature surface for these models; Postgres-only behaviors
(e.g. exact enum type names) aren't exercised here and are instead covered
by the Alembic migration itself plus manual/integration testing against a
real Postgres instance (see docs/testing.md).
"""
import os

os.environ.setdefault("ANTHROPIC_API_KEY", "test-key")
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from src.db.models import Base


@pytest.fixture()
def db_session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    session_local = sessionmaker(bind=engine)
    session = session_local()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()
