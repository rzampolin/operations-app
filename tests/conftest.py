"""Shared test fixtures."""

from __future__ import annotations

import os
import uuid

# Set test env vars BEFORE any app imports
os.environ.setdefault(
    "DATABASE_URL",
    "postgresql+asyncpg://clientflow:clientflow@localhost:5432/clientflow_test",
)
os.environ.setdefault(
    "DATABASE_URL_SYNC",
    "postgresql+psycopg2://clientflow:clientflow@localhost:5432/clientflow_test",
)
os.environ.setdefault("SECRET_KEY", "test-secret-key-not-for-production")
os.environ.setdefault("TOKEN_ENCRYPTION_KEY", "dGVzdC1lbmNyeXB0aW9uLWtleQ==")
os.environ.setdefault("ENV", "testing")

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.models import Base


@pytest.fixture(scope="session")
def test_engine():
    url = os.environ["DATABASE_URL"]
    return create_async_engine(url, echo=False)


@pytest.fixture(scope="session")
def session_factory(test_engine):
    return async_sessionmaker(test_engine, expire_on_commit=False)


@pytest.fixture(scope="session", autouse=True)
async def setup_database(test_engine):
    """Create all tables once per test session, drop at the end."""
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await test_engine.dispose()
