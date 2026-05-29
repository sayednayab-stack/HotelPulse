"""Test fixtures for HotelPulse backend tests.

Uses SQLite (with aiosqlite) for fast, isolated testing.
Registers SQLAlchemy @compiles handlers for PostgreSQL-specific types
(UUID, JSON) so the same ORM models work with SQLite.
"""

import asyncio
import os
import tempfile
import uuid
from typing import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy import event
from sqlalchemy.dialects.postgresql import UUID as PgUUID, JSON as PgJSON
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.pool import NullPool

from app.database import Base, get_db
from app.main import app


# ---------------------------------------------------------------------------
# SQLAlchemy @compiles handlers — make PostgreSQL types work on SQLite
# ---------------------------------------------------------------------------

@compiles(PgUUID, "sqlite")
def _compile_uuid_sqlite(element, compiler, **kw):
    """Render PostgreSQL UUID as VARCHAR(32) on SQLite."""
    return "VARCHAR(32)"


@compiles(PgJSON, "sqlite")
def _compile_json_sqlite(element, compiler, **kw):
    """Render PostgreSQL JSON as TEXT on SQLite."""
    return "TEXT"


# ---------------------------------------------------------------------------
# Event loop (required for session-scoped async fixtures in pytest-asyncio)
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session")
def event_loop():
    """Create a single event loop for the entire test session."""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    yield loop
    loop.close()


# ---------------------------------------------------------------------------
# Engine & database lifecycle
# ---------------------------------------------------------------------------

_TEST_DB_PATH: str = ""  # populated at fixture setup


@pytest_asyncio.fixture(scope="session")
async def test_engine():
    """Create a SQLite test engine with fresh tables.

    Uses a temporary file so each session starts clean.
    """
    global _TEST_DB_PATH
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp.close()
    _TEST_DB_PATH = tmp.name

    engine = create_async_engine(
        f"sqlite+aiosqlite:///{_TEST_DB_PATH}",
        connect_args={"check_same_thread": False},
        poolclass=NullPool,
    )

    # Enable WAL mode + foreign keys for SQLite
    @event.listens_for(engine.sync_engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    # Create all tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield engine

    # Teardown
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()
    os.unlink(_TEST_DB_PATH)


# ---------------------------------------------------------------------------
# Per-test database session
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture
async def db_session(test_engine) -> AsyncGenerator[AsyncSession, None]:
    """Provide a clean database session for each test.

    Rolls back any uncommitted changes after the test.
    """
    factory = async_sessionmaker(
        test_engine, class_=AsyncSession, expire_on_commit=False,
    )
    async with factory() as session:
        try:
            yield session
        finally:
            await session.rollback()


# ---------------------------------------------------------------------------
# FastAPI test client with overridden DB dependency
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture
async def client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    """Provide an httpx AsyncClient wired to the test database."""

    async def _override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    app.dependency_overrides.clear()


# ---------------------------------------------------------------------------
# Helper factories
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture
async def sample_property_data() -> dict:
    """Return a dict with valid property creation data."""
    return {
        "name": "The Taj Mahal Palace",
        "brand": "Taj",
        "chain_group": "Tata Hotels",
        "city": "Mumbai",
        "state": "Maharashtra",
        "country": "India",
        "total_rooms": 560,
        "avg_room_rate": 45000.0,
        "star_rating": 5,
        "tier": "luxury",
        "latitude": 18.9218,
        "longitude": 72.8320,
        "timezone": "Asia/Kolkata",
    }


@pytest_asyncio.fixture
async def created_property(client: AsyncClient, sample_property_data: dict) -> dict:
    """Create a property via the API and return the response data."""
    resp = await client.post("/api/v1/properties", json=sample_property_data)
    assert resp.status_code == 201
    return resp.json()
