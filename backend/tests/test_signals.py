"""Tests for the Signals API endpoints.

Covers:
  - GET/POST /api/v1/signals/sources     — signal source CRUD
  - GET     /api/v1/signals              — list signals (empty, filtered)
  - POST    /api/v1/signals              — ingest a signal
  - POST    /api/v1/signals/poll/{type}  — poll ingestion (with mocks)
  - GET     /api/v1/signals/summary      — aggregation
  - POST    /api/v1/signals/{id}/action-plan — action plan generation
"""

import uuid
from unittest.mock import patch, AsyncMock, MagicMock

import pytest
import pytest_asyncio
from httpx import AsyncClient

from app.models.signal import SignalCategory


# ===========================================================================
# Signal Sources
# ===========================================================================

class TestListSources:
    """GET /api/v1/signals/sources — list signal sources."""

    async def test_list_empty(self, client: AsyncClient):
        """Returns an empty list when no sources exist."""
        resp = await client.get("/api/v1/signals/sources")
        assert resp.status_code == 200
        assert resp.json() == []

    async def test_list_with_data(self, client: AsyncClient, sample_sources: list[dict]):
        """Returns created sources."""
        # sample_sources fixture creates 2 sources
        resp = await client.get("/api/v1/signals/sources")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) >= 2

    async def test_list_response_shape(self, client: AsyncClient):
        """Each source has the expected fields."""
        await client.post("/api/v1/signals/sources", json={
            "name": "Test Source",
            "source_type": "api",
            "category": "sports",
        })
        resp = await client.get("/api/v1/signals/sources")
        source = resp.json()[0]
        expected = {"id", "name", "source_type", "category", "config",
                    "is_active", "last_polled_at", "poll_interval_minutes", "created_at"}
        assert set(source.keys()) == expected


class TestCreateSource:
    """POST /api/v1/signals/sources — create a signal source."""

    async def test_create_success(self, client: AsyncClient):
        """Creates a source with valid data."""
        data = {
            "name": "IPL Matches",
            "source_type": "rss",
            "category": "sports",
            "poll_interval_minutes": 30,
        }
        resp = await client.post("/api/v1/signals/sources", json=data)
        assert resp.status_code == 201
        result = resp.json()
        assert result["name"] == "IPL Matches"
        assert result["category"] == "sports"
        assert result["is_active"] is True
        assert uuid.UUID(result["id"])

    async def test_create_requires_name(self, client: AsyncClient):
        """Returns 422 when name is missing."""
        resp = await client.post("/api/v1/signals/sources", json={
            "source_type": "api", "category": "sports",
        })
        assert resp.status_code == 422

    async def test_create_requires_category(self, client: AsyncClient):
        """Returns 422 when category is missing."""
        resp = await client.post("/api/v1/signals/sources", json={
            "name": "Test", "source_type": "api",
        })
        assert resp.status_code == 422

    async def test_create_invalid_category(self, client: AsyncClient):
        """Returns 422 for an invalid category enum value."""
        resp = await client.post("/api/v1/signals/sources", json={
            "name": "Test", "source_type": "api", "category": "invalid_cat",
        })
        assert resp.status_code == 422

    async def test_create_defaults(self, client: AsyncClient):
        """Check default values when optional fields are omitted."""
        resp = await client.post("/api/v1/signals/sources", json={
            "name": "Default Test", "source_type": "api", "category": "weather",
        })
        result = resp.json()
        assert result["poll_interval_minutes"] == 60  # schema default
        assert result["config"] is None
        assert result["is_active"] is True

    async def test_create_duplicate_name(self, client: AsyncClient):
        """Duplicate source name is rejected (DB unique constraint)."""
        data = {"name": "Unique", "source_type": "api", "category": "festival"}
        assert (await client.post("/api/v1/signals/sources", json=data)).status_code == 201
        resp = await client.post("/api/v1/signals/sources", json=data)
        assert resp.status_code == 500  # no try/except in endpoint for DB integrity errors


# ===========================================================================
# List Signals
# ===========================================================================

class TestListSignals:
    """GET /api/v1/signals — list demand signals."""

    async def test_list_empty(self, client: AsyncClient):
        """Returns an empty list when no signals exist."""
        resp = await client.get("/api/v1/signals")
        assert resp.status_code == 200
        assert resp.json() == []

    async def test_list_with_data(self, client: AsyncClient, sample_signals: list[dict]):
        """Returns all signals after creation."""
        resp = await client.get("/api/v1/signals")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 3  # sample_signals creates 3 signals

    async def test_list_filter_by_city(self, client: AsyncClient, sample_signals: list[dict]):
        """Filters signals by city (case-insensitive)."""
        resp = await client.get("/api/v1/signals", params={"city": "mumbai"})
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 1
        assert data[0]["city"] == "Mumbai"

    async def test_list_filter_by_category(self, client: AsyncClient, sample_signals: list[dict]):
        """Filters signals by category."""
        resp = await client.get("/api/v1/signals", params={"category": "sports"})
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 1
        assert data[0]["category"] == "sports"

    async def test_list_filter_invalid_category(self, client: AsyncClient):
        """Returns 400 for an invalid category value."""
        resp = await client.get("/api/v1/signals", params={"category": "nonexistent"})
        assert resp.status_code == 400
        assert "Invalid category" in resp.text

    async def test_list_filter_by_source_id(self, client: AsyncClient, sample_signals: list[dict]):
        """Filters signals by source_id."""
        # Get the source id from the first created source
        sources_resp = await client.get("/api/v1/signals/sources")
        source_id = sources_resp.json()[0]["id"]

        resp = await client.get("/api/v1/signals", params={"source_id": source_id})
        assert resp.status_code == 200
        # All 3 signals share the same source
        assert len(resp.json()) == 3

    async def test_list_filter_invalid_source_id(self, client: AsyncClient):
        """Returns 400 for an invalid source_id UUID format."""
        resp = await client.get("/api/v1/signals", params={"source_id": "not-a-uuid"})
        assert resp.status_code == 400
        assert "Invalid source_id format" in resp.text

    async def test_list_response_shape(self, client: AsyncClient, sample_signals: list[dict]):
        """Each signal has the expected fields."""
        resp = await client.get("/api/v1/signals")
        signal = resp.json()[0]
        expected = {
            "id", "source_id", "category", "title", "description", "url",
            "city", "state", "country", "event_start_date", "event_end_date",
            "detected_at", "expected_impact_pct", "confidence",
            "signal_strength", "raw_data", "created_at",
        }
        assert set(signal.keys()) == expected

    async def test_list_limit_200(self, client: AsyncClient, sample_signals: list[dict]):
        """The endpoint limits results to 200 (not hit here, but verifies shape)."""
        resp = await client.get("/api/v1/signals")
        assert len(resp.json()) <= 200

    async def test_filter_city_no_results(self, client: AsyncClient, sample_signals: list[dict]):
        """Returns empty list when no signals match the city filter."""
        resp = await client.get("/api/v1/signals", params={"city": "nonexistent"})
        assert resp.status_code == 200
        assert resp.json() == []


# ===========================================================================
# Ingest Signal (manual creation)
# ===========================================================================

class TestIngestSignal:
    """POST /api/v1/signals — manually ingest a signal."""

    async def test_ingest_success(self, client: AsyncClient, sample_sources: list[dict]):
        """Creates a signal with valid data."""
        source_id = sample_sources[0]["id"]
        data = {
            "source_id": source_id,
            "category": "sports",
            "title": "IPL Final 2026",
            "city": "Ahmedabad",
            "state": "Gujarat",
            "expected_impact_pct": 25.0,
            "confidence": 0.85,
            "signal_strength": 8,
        }
        resp = await client.post("/api/v1/signals", json=data)
        assert resp.status_code == 201
        result = resp.json()
        assert result["title"] == "IPL Final 2026"
        assert result["category"] == "sports"
        assert result["city"] == "Ahmedabad"
        assert result["expected_impact_pct"] == 25.0
        assert result["confidence"] == 0.85
        assert result["signal_strength"] == 8
        assert uuid.UUID(result["id"])

    async def test_ingest_requires_title(self, client: AsyncClient, sample_sources: list[dict]):
        """Returns 422 when title is missing."""
        source_id = sample_sources[0]["id"]
        resp = await client.post("/api/v1/signals", json={
            "source_id": source_id, "category": "weather",
        })
        assert resp.status_code == 422

    async def test_ingest_requires_source_id(self, client: AsyncClient):
        """Returns 422 when source_id is missing."""
        resp = await client.post("/api/v1/signals", json={
            "category": "weather", "title": "Test",
        })
        assert resp.status_code == 422

    async def test_ingest_invalid_category(self, client: AsyncClient, sample_sources: list[dict]):
        """Returns 422 for an invalid category enum."""
        source_id = sample_sources[0]["id"]
        resp = await client.post("/api/v1/signals", json={
            "source_id": source_id, "category": "invalid", "title": "Test",
        })
        assert resp.status_code == 422

    async def test_ingest_defaults(self, client: AsyncClient, sample_sources: list[dict]):
        """Check default values (country defaults to India)."""
        source_id = sample_sources[0]["id"]
        resp = await client.post("/api/v1/signals", json={
            "source_id": source_id, "category": "weather", "title": "Default Check",
        })
        result = resp.json()
        assert result["country"] == "India"
        assert result["detected_at"] is not None
        assert result["description"] is None
        assert result["url"] is None

    async def test_ingest_with_all_fields(self, client: AsyncClient, sample_sources: list[dict]):
        """All optional fields are persisted correctly."""
        source_id = sample_sources[0]["id"]
        data = {
            "source_id": source_id,
            "category": "festival",
            "title": "Diwali Celebrations",
            "description": "Grand Diwali celebrations across the city",
            "url": "https://example.com/diwali",
            "city": "Jaipur",
            "state": "Rajasthan",
            "country": "India",
            "event_start_date": "2026-10-28T00:00:00",
            "event_end_date": "2026-11-01T00:00:00",
            "expected_impact_pct": 30.0,
            "confidence": 0.9,
            "signal_strength": 9,
            "raw_data": {"source": "tourism_board", "verified": True},
        }
        resp = await client.post("/api/v1/signals", json=data)
        assert resp.status_code == 201
        result = resp.json()
        assert result["description"] == "Grand Diwali celebrations across the city"
        assert result["url"] == "https://example.com/diwali"
        assert result["raw_data"] == {"source": "tourism_board", "verified": True}


# ===========================================================================
# Poll Signal Source
# ===========================================================================

class TestPollSource:
    """POST /api/v1/signals/poll/{source_type} — trigger ingestion."""

    @patch("app.api.signals.SportsIngestion")
    async def test_poll_sports(self, mock_ingestion_cls, client: AsyncClient):
        """Polls a sports source and ingests signals."""
        # Mock the ingestion instance returned by SportsIngestion()
        mock_instance = MagicMock()
        mock_instance.poll = AsyncMock(return_value=[
            MagicMock(
                title="IPL Match: MI vs CSK",
                description=None, url=None, city="Mumbai", state=None,
                country="India", event_start_date=None, event_end_date=None,
                expected_impact_pct=15.0, confidence=0.8, signal_strength=7,
                to_dict=lambda: {
                    "source_name": "sports", "source_type": "rss", "category": "sports",
                    "title": "IPL Match: MI vs CSK", "city": "Mumbai",
                    "country": "India", "expected_impact_pct": 15.0,
                    "confidence": 0.8, "signal_strength": 7,
                },
            ),
            MagicMock(
                title="ISL Final: ATK vs BFC",
                description=None, url=None, city="Kolkata", state=None,
                country="India", event_start_date=None, event_end_date=None,
                expected_impact_pct=20.0, confidence=0.75, signal_strength=8,
                to_dict=lambda: {
                    "source_name": "sports", "source_type": "rss", "category": "sports",
                    "title": "ISL Final: ATK vs BFC", "city": "Kolkata",
                    "country": "India", "expected_impact_pct": 20.0,
                    "confidence": 0.75, "signal_strength": 8,
                },
            ),
        ])
        mock_instance.close = AsyncMock()
        mock_ingestion_cls.return_value = mock_instance

        resp = await client.post("/api/v1/signals/poll/sports")
        assert resp.status_code == 200
        data = resp.json()
        assert data["source"] == "sports"
        assert data["signals_ingested"] == 2
        assert data["signals_fetched"] == 2

    async def test_poll_unknown_source(self, client: AsyncClient):
        """Returns 400 for an unknown source type."""
        resp = await client.post("/api/v1/signals/poll/unknown_source")
        assert resp.status_code == 400
        assert "Unknown source type" in resp.text

    @patch("app.api.signals.WeatherIngestion")
    async def test_poll_weather(self, mock_ingestion_cls, client: AsyncClient):
        """Polls weather source successfully."""
        mock_instance = MagicMock()
        mock_instance.poll = AsyncMock(return_value=[
            MagicMock(
                title="Monsoon Alert: Mumbai",
                description=None, url=None, city="Mumbai", state="Maharashtra",
                country="India", event_start_date=None, event_end_date=None,
                expected_impact_pct=5.0, confidence=0.9, signal_strength=6,
                to_dict=lambda: {
                    "source_name": "weather", "source_type": "api", "category": "weather",
                    "title": "Monsoon Alert: Mumbai", "city": "Mumbai",
                    "country": "India", "expected_impact_pct": 5.0,
                    "confidence": 0.9, "signal_strength": 6,
                },
            ),
        ])
        mock_instance.close = AsyncMock()
        mock_ingestion_cls.return_value = mock_instance

        resp = await client.post("/api/v1/signals/poll/weather")
        assert resp.status_code == 200
        assert resp.json()["signals_ingested"] == 1

    @patch("app.api.signals.SocialIngestion")
    async def test_poll_deduplication(self, mock_ingestion_cls, client: AsyncClient):
        """Running poll twice skips duplicates."""
        mock_instance = MagicMock()
        signal = MagicMock(
            title="Trending: Goa Beaches",
            description=None, url=None, city="Goa", state="Goa",
            country="India", event_start_date=None, event_end_date=None,
            expected_impact_pct=10.0, confidence=0.7, signal_strength=5,
            to_dict=lambda: {
                "source_name": "social", "source_type": "api", "category": "social_media",
                "title": "Trending: Goa Beaches", "city": "Goa",
                "country": "India", "expected_impact_pct": 10.0,
                "confidence": 0.7, "signal_strength": 5,
            },
        )
        mock_instance.poll = AsyncMock(return_value=[signal])
        mock_instance.close = AsyncMock()
        mock_ingestion_cls.return_value = mock_instance

        # First poll — ingests 1
        resp1 = await client.post("/api/v1/signals/poll/social")
        assert resp1.json()["signals_ingested"] == 1

        # Second poll — deduplicates, 0 ingested
        resp2 = await client.post("/api/v1/signals/poll/social")
        assert resp2.json()["signals_ingested"] == 0
        assert resp2.json()["signals_skipped"] == 1
        assert resp2.json()["signals_fetched"] == 1


# ===========================================================================
# Signal Summary
# ===========================================================================

class TestSignalSummary:
    """GET /api/v1/signals/summary — aggregated signal summary."""

    async def test_summary_empty(self, client: AsyncClient):
        """Returns zero counts when no signals exist."""
        resp = await client.get("/api/v1/signals/summary")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total_signals"] == 0
        assert data["by_category"] == {}
        assert data["by_city"] == {}
        assert data["top_categories"] == []

    async def test_summary_with_data(self, client: AsyncClient, sample_signals: list[dict]):
        """Returns correct aggregated counts."""
        resp = await client.get("/api/v1/signals/summary")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total_signals"] == 3
        assert data["by_category"]["sports"] == 1
        assert data["by_category"]["festival"] == 1
        assert data["by_category"]["weather"] == 1
        assert data["by_city"]["Mumbai"] == 1
        assert data["by_city"]["Delhi"] == 2

    async def test_summary_filtered_by_city(self, client: AsyncClient, sample_signals: list[dict]):
        """Filters summary to a specific city."""
        resp = await client.get("/api/v1/signals/summary", params={"city": "Mumbai"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["total_signals"] == 1
        assert "Mumbai" in data["by_city"]

    async def test_summary_top_categories(self, client: AsyncClient, sample_signals: list[dict]):
        """Returns top categories sorted by count descending."""
        resp = await client.get("/api/v1/signals/summary")
        data = resp.json()
        top = data["top_categories"]
        assert len(top) == 3  # 3 categories
        # Should be sorted by count descending; all have 1, so any order is fine
        assert all(count >= 1 for _, count in top)


# ===========================================================================
# Action Plan
# ===========================================================================

class TestActionPlan:
    """POST /api/v1/signals/{id}/action-plan — generate action plan."""

    async def test_action_plan_template(self, client: AsyncClient, sample_signals: list[dict]):
        """Returns a template action plan (no LLM key configured in test env)."""
        # sample_signals creates signals; settings.LLM_API_KEY is None so uses template
        signal_id = sample_signals[0]["id"]
        resp = await client.post(f"/api/v1/signals/{signal_id}/action-plan")
        assert resp.status_code == 200
        data = resp.json()
        assert data["signal_id"] == signal_id
        assert "plan" in data
        plan = data["plan"]
        # Template plan should include numbered points
        assert "1. [Pricing]" in plan
        assert "2. [Staffing]" in plan
        assert "3. [Inventory]" in plan

    async def test_action_plan_nonexistent(self, client: AsyncClient):
        """Returns 404 for a non-existent signal."""
        fake_id = "00000000-0000-0000-0000-000000000000"
        resp = await client.post(f"/api/v1/signals/{fake_id}/action-plan")
        assert resp.status_code == 404
        assert "Signal not found" in resp.text

    async def test_action_plan_invalid_id(self, client: AsyncClient):
        """Returns 400 for an invalid UUID."""
        resp = await client.post("/api/v1/signals/bad-id/action-plan")
        assert resp.status_code == 400
        assert "Invalid signal ID" in resp.text

    async def test_action_plan_impact_based_pricing(self, client: AsyncClient, sample_signals: list[dict]):
        """Template plan uses impact percentage for pricing suggestion."""
        signal_id = sample_signals[0]["id"]  # sports signal with expected_impact_pct=15
        resp = await client.post(f"/api/v1/signals/{signal_id}/action-plan")
        plan = resp.json()["plan"]
        # Impact is > 10, so price adjustment should be "+15%" (min(15, 25))
        assert "+15%" in plan

    async def test_action_plan_low_impact(self, client: AsyncClient, sample_sources: list[dict]):
        """Low impact signals get the default +10% pricing suggestion."""
        # Create a signal with low impact
        source_id = sample_sources[0]["id"]
        create_resp = await client.post("/api/v1/signals", json={
            "source_id": source_id,
            "category": "weather",
            "title": "Mild Weather Alert",
            "city": "Goa",
            "expected_impact_pct": 5.0,
        })
        signal_id = create_resp.json()["id"]

        resp = await client.post(f"/api/v1/signals/{signal_id}/action-plan")
        plan = resp.json()["plan"]
        assert "+10%" in plan  # impact <= 10, so uses default +10%


# ===========================================================================
# Fixtures — signal sources and signals for test data
# ===========================================================================

@pytest_asyncio.fixture
async def sample_sources(client: AsyncClient) -> list[dict]:
    """Create 2 signal sources and return them."""
    sources = []
    for name, cat in [("Test Sports Source", "sports"), ("Test Weather Source", "weather")]:
        resp = await client.post("/api/v1/signals/sources", json={
            "name": name,
            "source_type": "api",
            "category": cat,
        })
        sources.append(resp.json())
    return sources


@pytest_asyncio.fixture
async def sample_signals(client: AsyncClient, sample_sources: list[dict]) -> list[dict]:
    """Create 3 signals across different categories and cities."""
    source_id = sample_sources[0]["id"]
    signals_data = [
        {"source_id": source_id, "category": "sports", "title": "IPL Match: MI vs CSK",
         "city": "Mumbai", "state": "Maharashtra", "expected_impact_pct": 15.0, "confidence": 0.8},
        {"source_id": source_id, "category": "festival", "title": "Diwali in Delhi",
         "city": "Delhi", "state": "Delhi", "expected_impact_pct": 30.0, "confidence": 0.9},
        {"source_id": source_id, "category": "weather", "title": "Winter Alert: Delhi",
         "city": "Delhi", "state": "Delhi", "expected_impact_pct": 8.0, "confidence": 0.7},
    ]
    created = []
    for data in signals_data:
        resp = await client.post("/api/v1/signals", json=data)
        created.append(resp.json())
    return created
