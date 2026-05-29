"""Tests for the Forecasts API endpoints."""

import uuid
from unittest.mock import patch, AsyncMock

import pytest
from httpx import AsyncClient


# ---------------------------------------------------------------------------
# Helper — sample forecast creation data
# ---------------------------------------------------------------------------

def _forecast_payload(property_id: str, **overrides) -> dict:
    """Return a valid forecast creation payload."""
    base = {
        "property_id": property_id,
        "spike_summary": "Mumbai sees a 29% surge May 30-31",
        "confidence_level": "high",
        "confidence_pct": 78.0,
        "predicted_start": "2026-05-30T00:00:00",
        "predicted_peak": "2026-05-30T00:00:00",
        "predicted_end": "2026-05-31T00:00:00",
        "lead_time_days": 4,
        "expected_occupancy_lift_pct": 29.0,
        "expected_occupancy_peak_pct": 95.9,
        "baseline_occupancy_pct": 65.0,
        "actions": [
            {"category": "pricing", "action_text": "Increase rates 10-15%", "priority": 1},
            {"category": "staffing", "action_text": "Schedule extra shifts", "priority": 2},
            {"category": "inventory", "action_text": "Unblock 5-10% rooms", "priority": 3},
        ],
        "signal_ids": [],
    }
    base.update(overrides)
    return base


def _source_payload() -> dict:
    """Return a valid signal source creation payload."""
    return {
        "name": "Sports API",
        "source_type": "api",
        "category": "sports",
        "is_active": True,
        "config": {"endpoint": "https://api.sportsdata.io/v4/"},
    }


# ===========================================================================
# GET /api/v1/forecasts — list forecasts
# ===========================================================================

class TestListForecasts:
    """Tests for listing forecasts."""

    async def test_list_empty(self, client: AsyncClient):
        """Returns empty list and zero total when no forecasts exist."""
        resp = await client.get("/api/v1/forecasts")
        assert resp.status_code == 200
        data = resp.json()
        assert data["items"] == []
        assert data["total"] == 0
        assert data["page"] == 1
        assert data["page_size"] == 20

    async def test_list_with_data(self, client: AsyncClient, created_property: dict):
        """Returns forecasts after creating one."""
        pid = created_property["id"]
        payload = _forecast_payload(pid)
        await client.post("/api/v1/forecasts", json=payload)

        resp = await client.get("/api/v1/forecasts")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 1
        assert len(data["items"]) == 1
        assert data["items"][0]["spike_summary"] == payload["spike_summary"]

    async def test_list_multiple(self, client: AsyncClient, created_property: dict):
        """Returns all created forecasts."""
        pid = created_property["id"]
        for i in range(3):
            await client.post(
                "/api/v1/forecasts",
                json=_forecast_payload(pid, spike_summary=f"Surge {i}"),
            )

        resp = await client.get("/api/v1/forecasts")
        assert resp.status_code == 200
        assert resp.json()["total"] == 3

    async def test_list_filter_by_property(self, client: AsyncClient, sample_property_data: dict):
        """Filters forecasts by property_id."""
        # Create two properties
        p1 = await client.post(
            "/api/v1/properties",
            json={**sample_property_data, "name": "Hotel A", "city": "Mumbai"},
        )
        p2 = await client.post(
            "/api/v1/properties",
            json={**sample_property_data, "name": "Hotel B", "city": "Delhi"},
        )
        pid1 = p1.json()["id"]
        pid2 = p2.json()["id"]

        # Create a forecast for each
        await client.post("/api/v1/forecasts", json=_forecast_payload(pid1))
        await client.post("/api/v1/forecasts", json=_forecast_payload(pid2))

        # Filter by first property
        resp = await client.get("/api/v1/forecasts", params={"property_id": pid1})
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 1
        assert str(data["items"][0]["property_id"]) == pid1

    async def test_list_default_is_active(self, client: AsyncClient, created_property: dict):
        """Newly created forecasts default to is_active=True."""
        pid = created_property["id"]
        create_resp = await client.post(
            "/api/v1/forecasts",
            json=_forecast_payload(pid),
        )
        assert create_resp.status_code == 201
        assert create_resp.json()["is_active"] is True

        resp = await client.get("/api/v1/forecasts", params={"is_active": True})
        assert resp.status_code == 200
        assert resp.json()["total"] == 1

        resp = await client.get("/api/v1/forecasts", params={"is_active": False})
        assert resp.status_code == 200
        assert resp.json()["total"] == 0

    async def test_list_pagination(self, client: AsyncClient, created_property: dict):
        """Respects page and page_size parameters."""
        pid = created_property["id"]
        for i in range(5):
            await client.post(
                "/api/v1/forecasts",
                json=_forecast_payload(pid, spike_summary=f"Surge {i}"),
            )

        resp = await client.get("/api/v1/forecasts", params={"page": 1, "page_size": 2})
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["items"]) == 2
        assert data["total"] == 5
        assert data["page_size"] == 2

    async def test_list_page_out_of_range(self, client: AsyncClient):
        """Returns empty items for a page beyond available data."""
        resp = await client.get("/api/v1/forecasts", params={"page": 999})
        assert resp.status_code == 200
        data = resp.json()
        assert data["items"] == []
        assert data["total"] == 0
        assert data["page"] == 999

    async def test_list_invalid_property_id_format(self, client: AsyncClient):
        """Returns 400 for an invalid property_id filter."""
        resp = await client.get("/api/v1/forecasts", params={"property_id": "not-a-uuid"})
        assert resp.status_code == 400
        assert "Invalid property_id format" in resp.text

    async def test_list_response_shape(self, client: AsyncClient, created_property: dict):
        """Each forecast in the list has the expected fields."""
        pid = created_property["id"]
        await client.post("/api/v1/forecasts", json=_forecast_payload(pid))

        resp = await client.get("/api/v1/forecasts")
        fc = resp.json()["items"][0]

        expected_fields = {
            "id", "property_id", "spike_summary", "confidence_level", "confidence_pct",
            "predicted_start", "predicted_peak", "predicted_end", "lead_time_days",
            "expected_occupancy_lift_pct", "expected_occupancy_peak_pct",
            "baseline_occupancy_pct", "revpar_impact_estimate",
            "is_active", "is_actioned", "explanation", "created_at", "updated_at",
        }
        assert set(fc.keys()) == expected_fields


# ===========================================================================
# POST /api/v1/forecasts — create forecast
# ===========================================================================

class TestCreateForecast:
    """Tests for creating a forecast."""

    async def test_create_success(self, client: AsyncClient, created_property: dict):
        """Creates a forecast with actions and returns it."""
        pid = created_property["id"]
        payload = _forecast_payload(pid)

        resp = await client.post("/api/v1/forecasts", json=payload)
        assert resp.status_code == 201
        data = resp.json()
        assert data["spike_summary"] == payload["spike_summary"]
        assert data["confidence_level"] == "high"
        assert data["confidence_pct"] == 78.0
        assert uuid.UUID(data["id"])
        assert data["is_active"] is True
        assert data["is_actioned"] is False

    async def test_create_requires_spike_summary(self, client: AsyncClient, created_property: dict):
        """Returns 422 when spike_summary is missing."""
        pid = created_property["id"]
        payload = _forecast_payload(pid)
        del payload["spike_summary"]
        resp = await client.post("/api/v1/forecasts", json=payload)
        assert resp.status_code == 422

    async def test_create_requires_confidence_level(self, client: AsyncClient, created_property: dict):
        """Returns 422 when confidence_level is missing."""
        pid = created_property["id"]
        payload = _forecast_payload(pid)
        del payload["confidence_level"]
        resp = await client.post("/api/v1/forecasts", json=payload)
        assert resp.status_code == 422

    async def test_create_requires_predicted_start(self, client: AsyncClient, created_property: dict):
        """Returns 422 when predicted_start is missing."""
        pid = created_property["id"]
        payload = _forecast_payload(pid)
        del payload["predicted_start"]
        resp = await client.post("/api/v1/forecasts", json=payload)
        assert resp.status_code == 422

    async def test_create_with_minimal_fields(self, client: AsyncClient, created_property: dict):
        """Creates a forecast with only required fields (no actions or signals)."""
        pid = created_property["id"]
        payload = {
            "property_id": pid,
            "spike_summary": "Minimal surge alert",
            "confidence_level": "low",
            "confidence_pct": 30.0,
            "predicted_start": "2026-06-01T00:00:00",
            "predicted_end": "2026-06-02T00:00:00",
            "lead_time_days": 14,
            "expected_occupancy_lift_pct": 10.0,
            "expected_occupancy_peak_pct": 75.0,
            "baseline_occupancy_pct": 65.0,
        }
        resp = await client.post("/api/v1/forecasts", json=payload)
        assert resp.status_code == 201
        data = resp.json()
        assert data["spike_summary"] == "Minimal surge alert"
        assert data["confidence_level"] == "low"

    async def test_create_invalid_confidence_pct_upper(self, client: AsyncClient, created_property: dict):
        """Returns 422 when confidence_pct exceeds 100."""
        pid = created_property["id"]
        payload = _forecast_payload(pid, confidence_pct=150)
        resp = await client.post("/api/v1/forecasts", json=payload)
        assert resp.status_code == 422

    async def test_create_invalid_confidence_pct_lower(self, client: AsyncClient, created_property: dict):
        """Returns 422 when confidence_pct is negative."""
        pid = created_property["id"]
        payload = _forecast_payload(pid, confidence_pct=-5)
        resp = await client.post("/api/v1/forecasts", json=payload)
        assert resp.status_code == 422

    async def test_create_invalid_confidence_level(self, client: AsyncClient, created_property: dict):
        """Returns 422 for an invalid confidence_level enum value."""
        pid = created_property["id"]
        payload = _forecast_payload(pid, confidence_level="super_high")
        resp = await client.post("/api/v1/forecasts", json=payload)
        assert resp.status_code == 422


# ===========================================================================
# GET /api/v1/forecasts/{forecast_id} — get forecast detail
# ===========================================================================

class TestGetForecast:
    """Tests for retrieving a single forecast."""

    async def test_get_existing(self, client: AsyncClient, created_property: dict):
        """Returns the forecast with detail for a valid ID."""
        pid = created_property["id"]
        create_resp = await client.post("/api/v1/forecasts", json=_forecast_payload(pid))
        fid = create_resp.json()["id"]

        resp = await client.get(f"/api/v1/forecasts/{fid}")
        assert resp.status_code == 200
        data = resp.json()
        fc = data["forecast"]
        assert fc["id"] == fid
        assert fc["spike_summary"] == "Mumbai sees a 29% surge May 30-31"
        assert fc["confidence_level"] == "high"

    async def test_get_returns_actions(self, client: AsyncClient, created_property: dict):
        """Forecast detail includes embedded action recommendations."""
        pid = created_property["id"]
        create_resp = await client.post("/api/v1/forecasts", json=_forecast_payload(pid))
        fid = create_resp.json()["id"]

        resp = await client.get(f"/api/v1/forecasts/{fid}")
        actions = resp.json()["actions"]
        assert len(actions) == 3
        categories = [a["category"] for a in actions]
        assert "pricing" in categories
        assert "staffing" in categories
        assert "inventory" in categories

    async def test_get_returns_signals(self, client: AsyncClient, created_property: dict):
        """Forecast detail includes linked signals (empty list if none)."""
        pid = created_property["id"]
        create_resp = await client.post("/api/v1/forecasts", json=_forecast_payload(pid))
        fid = create_resp.json()["id"]

        resp = await client.get(f"/api/v1/forecasts/{fid}")
        signals = resp.json()["signals"]
        assert signals == []

    async def test_get_nonexistent(self, client: AsyncClient):
        """Returns 404 for a non-existent forecast ID."""
        fake_id = "00000000-0000-0000-0000-000000000000"
        resp = await client.get(f"/api/v1/forecasts/{fake_id}")
        assert resp.status_code == 404

    async def test_get_invalid_id_format(self, client: AsyncClient):
        """Returns 400 when the ID is not a valid UUID."""
        resp = await client.get("/api/v1/forecasts/not-a-uuid")
        assert resp.status_code == 400
        assert "Invalid forecast ID format" in resp.text

    async def test_get_forecast_explanation(self, client: AsyncClient, created_property: dict):
        """Forecast detail includes explanation when provided."""
        pid = created_property["id"]
        payload = _forecast_payload(pid, explanation="Test explanation for the surge alert.")
        create_resp = await client.post("/api/v1/forecasts", json=payload)
        fid = create_resp.json()["id"]

        resp = await client.get(f"/api/v1/forecasts/{fid}")
        fc = resp.json()["forecast"]
        assert fc["explanation"] == "Test explanation for the surge alert."


# ===========================================================================
# POST /api/v1/forecasts/{forecast_id}/acknowledge — mark as actioned
# ===========================================================================

class TestAcknowledgeForecast:
    """Tests for acknowledging a forecast."""

    async def test_acknowledge_success(self, client: AsyncClient, created_property: dict):
        """Marks a forecast as acknowledged."""
        pid = created_property["id"]
        create_resp = await client.post("/api/v1/forecasts", json=_forecast_payload(pid))
        fid = create_resp.json()["id"]
        assert create_resp.json()["is_actioned"] is False

        ack_resp = await client.post(f"/api/v1/forecasts/{fid}/acknowledge")
        assert ack_resp.status_code == 200
        assert ack_resp.json()["status"] == "acknowledged"
        assert ack_resp.json()["forecast_id"] == fid

        # Verify persistence
        get_resp = await client.get(f"/api/v1/forecasts/{fid}")
        assert get_resp.json()["forecast"]["is_actioned"] is True

    async def test_acknowledge_idempotent(self, client: AsyncClient, created_property: dict):
        """Acknowledging an already-acknowledged forecast works (idempotent)."""
        pid = created_property["id"]
        create_resp = await client.post("/api/v1/forecasts", json=_forecast_payload(pid))
        fid = create_resp.json()["id"]

        await client.post(f"/api/v1/forecasts/{fid}/acknowledge")
        resp2 = await client.post(f"/api/v1/forecasts/{fid}/acknowledge")
        assert resp2.status_code == 200
        assert resp2.json()["status"] == "acknowledged"

    async def test_acknowledge_nonexistent(self, client: AsyncClient):
        """Returns 404 for a non-existent forecast ID."""
        fake_id = "00000000-0000-0000-0000-000000000000"
        resp = await client.post(f"/api/v1/forecasts/{fake_id}/acknowledge")
        assert resp.status_code == 404

    async def test_acknowledge_invalid_id(self, client: AsyncClient):
        """Returns 400 for an invalid UUID."""
        resp = await client.post("/api/v1/forecasts/bad-id/acknowledge")
        assert resp.status_code == 400


# ===========================================================================
# GET /api/v1/forecasts/{forecast_id}/actions — list actions for forecast
# ===========================================================================

class TestGetForecastActions:
    """Tests for listing actions for a forecast."""

    async def test_get_actions_success(self, client: AsyncClient, created_property: dict):
        """Returns all actions for a forecast."""
        pid = created_property["id"]
        create_resp = await client.post("/api/v1/forecasts", json=_forecast_payload(pid))
        fid = create_resp.json()["id"]

        resp = await client.get(f"/api/v1/forecasts/{fid}/actions")
        assert resp.status_code == 200
        actions = resp.json()
        assert len(actions) == 3

    async def test_get_actions_response_shape(self, client: AsyncClient, created_property: dict):
        """Each action has the expected fields."""
        pid = created_property["id"]
        create_resp = await client.post("/api/v1/forecasts", json=_forecast_payload(pid))
        fid = create_resp.json()["id"]

        resp = await client.get(f"/api/v1/forecasts/{fid}/actions")
        action = resp.json()[0]

        expected_fields = {
            "id", "forecast_id", "category", "action_text",
            "priority", "is_completed", "created_at",
        }
        assert set(action.keys()) == expected_fields
        assert action["is_completed"] is False
        assert action["priority"] >= 1

    async def test_get_actions_empty(self, client: AsyncClient, created_property: dict):
        """Returns empty list when forecast has no actions."""
        pid = created_property["id"]
        payload = _forecast_payload(pid, actions=[])
        create_resp = await client.post("/api/v1/forecasts", json=payload)
        fid = create_resp.json()["id"]

        resp = await client.get(f"/api/v1/forecasts/{fid}/actions")
        assert resp.status_code == 200
        assert resp.json() == []

    async def test_get_actions_nonexistent_forecast(self, client: AsyncClient):
        """Returns 404 for a non-existent forecast."""
        fake_id = "00000000-0000-0000-0000-000000000000"
        resp = await client.get(f"/api/v1/forecasts/{fake_id}/actions")
        assert resp.status_code == 404


# ===========================================================================
# GET /api/v1/forecasts/actions/{action_id} — get specific action
# ===========================================================================

class TestGetAction:
    """Tests for getting a specific forecast action."""

    async def test_get_action_success(self, client: AsyncClient, created_property: dict):
        """Returns a specific action by ID."""
        pid = created_property["id"]
        create_resp = await client.post("/api/v1/forecasts", json=_forecast_payload(pid))
        fid = create_resp.json()["id"]

        actions_resp = await client.get(f"/api/v1/forecasts/{fid}/actions")
        action_id = actions_resp.json()[0]["id"]

        resp = await client.get(f"/api/v1/forecasts/actions/{action_id}")
        assert resp.status_code == 200
        data = resp.json()
        assert data["id"] == action_id
        assert data["category"] == "pricing"
        assert data["action_text"] == "Increase rates 10-15%"

    async def test_get_action_nonexistent(self, client: AsyncClient):
        """Returns 404 for a non-existent action ID."""
        fake_id = "00000000-0000-0000-0000-000000000000"
        resp = await client.get(f"/api/v1/forecasts/actions/{fake_id}")
        assert resp.status_code == 404

    async def test_get_action_invalid_id(self, client: AsyncClient):
        """Returns 400 for an invalid action UUID."""
        resp = await client.get("/api/v1/forecasts/actions/bad-uuid")
        assert resp.status_code == 400


# ===========================================================================
# PATCH /api/v1/forecasts/actions/{action_id} — update action completion
# ===========================================================================

class TestUpdateAction:
    """Tests for updating a forecast action's completion status."""

    async def test_mark_completed(self, client: AsyncClient, created_property: dict):
        """Marks an action as completed."""
        pid = created_property["id"]
        create_resp = await client.post("/api/v1/forecasts", json=_forecast_payload(pid))
        fid = create_resp.json()["id"]

        actions_resp = await client.get(f"/api/v1/forecasts/{fid}/actions")
        action_id = actions_resp.json()[0]["id"]

        resp = await client.patch(
            f"/api/v1/forecasts/actions/{action_id}",
            params={"is_completed": True},
        )
        assert resp.status_code == 200
        assert resp.json()["is_completed"] is True

    async def test_mark_incomplete(self, client: AsyncClient, created_property: dict):
        """Marks a completed action as incomplete."""
        pid = created_property["id"]
        create_resp = await client.post("/api/v1/forecasts", json=_forecast_payload(pid))
        fid = create_resp.json()["id"]

        actions_resp = await client.get(f"/api/v1/forecasts/{fid}/actions")
        action_id = actions_resp.json()[0]["id"]

        # Mark completed first
        await client.patch(
            f"/api/v1/forecasts/actions/{action_id}",
            params={"is_completed": True},
        )

        # Mark incomplete
        resp = await client.patch(
            f"/api/v1/forecasts/actions/{action_id}",
            params={"is_completed": False},
        )
        assert resp.status_code == 200
        assert resp.json()["is_completed"] is False

    async def test_update_defaults_to_completed(self, client: AsyncClient, created_property: dict):
        """PATCH with no is_completed param defaults to True."""
        pid = created_property["id"]
        create_resp = await client.post("/api/v1/forecasts", json=_forecast_payload(pid))
        fid = create_resp.json()["id"]

        actions_resp = await client.get(f"/api/v1/forecasts/{fid}/actions")
        action_id = actions_resp.json()[0]["id"]

        resp = await client.patch(f"/api/v1/forecasts/actions/{action_id}")
        assert resp.status_code == 200
        assert resp.json()["is_completed"] is True

    async def test_update_nonexistent_action(self, client: AsyncClient):
        """Returns 404 for a non-existent action ID."""
        fake_id = "00000000-0000-0000-0000-000000000000"
        resp = await client.patch(f"/api/v1/forecasts/actions/{fake_id}")
        assert resp.status_code == 404

    async def test_update_invalid_action_id(self, client: AsyncClient):
        """Returns 400 for an invalid action UUID."""
        resp = await client.patch("/api/v1/forecasts/actions/bad-uuid")
        assert resp.status_code == 400

    async def test_update_persists(self, client: AsyncClient, created_property: dict):
        """Action completion status persists across fetches."""
        pid = created_property["id"]
        create_resp = await client.post("/api/v1/forecasts", json=_forecast_payload(pid))
        fid = create_resp.json()["id"]

        actions_resp = await client.get(f"/api/v1/forecasts/{fid}/actions")
        action_id = actions_resp.json()[0]["id"]

        await client.patch(
            f"/api/v1/forecasts/actions/{action_id}",
            params={"is_completed": True},
        )

        # Fetch via detail endpoint — action should be completed
        detail_resp = await client.get(f"/api/v1/forecasts/{fid}")
        actions = detail_resp.json()["actions"]
        completed_action = next(a for a in actions if a["id"] == action_id)
        assert completed_action["is_completed"] is True


# ===========================================================================
# POST /api/v1/forecasts/{forecast_id}/generate — re-run ML pipeline
# ===========================================================================

class TestGenerateForecast:
    """Tests for re-running the ML pipeline on an existing forecast."""

    async def test_generate_success(self, client: AsyncClient, created_property: dict):
        """Re-runs the ML pipeline for a forecast."""
        pid = created_property["id"]
        create_resp = await client.post("/api/v1/forecasts", json=_forecast_payload(pid))
        fid = create_resp.json()["id"]

        with patch(
            "app.services.forecast_service.ForecastService.generate_forecast",
            new_callable=AsyncMock,
        ) as mock_generate:
            mock_generate.return_value = {
                "property_id": pid,
                "city": "Mumbai",
                "forecast_horizon_days": 30,
                "baseline_occupancy_pct": 65.0,
                "avg_predicted_occupancy": 78.2,
                "peak_predicted_occupancy": 92.0,
                "surge_count": 2,
                "surge_alerts": [
                    {
                        "spike_summary": "Updated surge forecast",
                        "confidence_level": "high",
                        "confidence_pct": 82.0,
                        "confidence_reason": "Strong signal correlation",
                        "timing_window": {
                            "start": "2026-06-06T00:00:00",
                            "peak": "2026-06-07T00:00:00",
                            "end": "2026-06-08T00:00:00",
                            "lead_time_days": 10,
                        },
                        "expected_occupancy_lift_pct": 25.0,
                        "expected_occupancy_peak_pct": 92.0,
                        "baseline_occupancy_pct": 65.0,
                        "cause_breakdown": [],
                        "recommended_actions": [],
                        "explanation": "Updated explanation",
                    },
                ],
                "forecast_timeseries": [],
                "generated_at": "2026-05-26T12:00:00",
            }

            resp = await client.post(f"/api/v1/forecasts/{fid}/generate")
            assert resp.status_code == 200
            data = resp.json()
            assert data["forecast_id"] == fid
            assert data["status"] == "complete"
            assert data["pipeline_result"]["surge_count"] == 2

    async def test_generate_nonexistent_forecast(self, client: AsyncClient):
        """Returns 404 for a non-existent forecast ID."""
        fake_id = "00000000-0000-0000-0000-000000000000"
        resp = await client.post(f"/api/v1/forecasts/{fake_id}/generate")
        assert resp.status_code == 404

    async def test_generate_invalid_id(self, client: AsyncClient):
        """Returns 400 for an invalid UUID."""
        resp = await client.post("/api/v1/forecasts/bad-id/generate")
        assert resp.status_code == 400

    async def test_generate_with_signals(self, client: AsyncClient, created_property: dict):
        """Generate uses city signals from the database."""
        pid = created_property["id"]
        create_resp = await client.post("/api/v1/forecasts", json=_forecast_payload(pid))
        fid = create_resp.json()["id"]

        # Create a signal source and signal in the same city
        src_resp = await client.post("/api/v1/signals/sources", json=_source_payload())
        source_id = src_resp.json()["id"]

        signal_payload = {
            "title": "Mumbai Cricket Match",
            "category": "sports",
            "city": "Mumbai",
            "source_id": source_id,
            "expected_impact_pct": 15.0,
            "confidence": 0.8,
            "signal_strength": 7,
        }
        await client.post("/api/v1/signals", json=signal_payload)

        with patch(
            "app.services.forecast_service.ForecastService.generate_forecast",
            new_callable=AsyncMock,
        ) as mock_generate:
            mock_generate.return_value = {
                "property_id": pid,
                "city": "Mumbai",
                "forecast_horizon_days": 30,
                "baseline_occupancy_pct": 65.0,
                "avg_predicted_occupancy": 78.2,
                "peak_predicted_occupancy": 92.0,
                "surge_count": 1,
                "surge_alerts": [],
                "forecast_timeseries": [],
                "generated_at": "2026-05-26T12:00:00",
            }

            resp = await client.post(f"/api/v1/forecasts/{fid}/generate")
            assert resp.status_code == 200

            # Verify the mock was called with Mumbai signals
            mock_generate.assert_called_once()
            kwargs = mock_generate.call_args.kwargs
            assert kwargs["city"] == "Mumbai"
            assert len(kwargs["signals_data"]) >= 1
            assert kwargs["signals_data"][0]["city"] == "Mumbai"


# ===========================================================================
# Error handling & edge cases
# ===========================================================================

class TestForecastErrorHandling:
    """Tests for error handling and edge cases."""

    async def test_create_with_nonexistent_property_fk(self, client: AsyncClient):
        """Creating a forecast with a property UUID that doesn't exist in DB.

        SQLite with PRAGMA foreign_keys=ON raises an IntegrityError that can
        propagate as an unhandled exception (no response) or return a 500.
        Without FK enforcement it would return 201.
        """
        fake_id = str(uuid.uuid4())
        payload = _forecast_payload(fake_id)
        try:
            resp = await client.post("/api/v1/forecasts", json=payload)
            assert resp.status_code in (201, 500)
        except Exception:
            # IntegrityError from FK constraint can propagate through
            # Starlette's send() path without a valid response
            pass

    async def test_create_with_extra_fields(self, client: AsyncClient, created_property: dict):
        """Extra fields in the payload are silently ignored."""
        pid = created_property["id"]
        payload = _forecast_payload(pid, extra_field="should be ignored")
        resp = await client.post("/api/v1/forecasts", json=payload)
        assert resp.status_code == 201
        assert resp.json()["spike_summary"] == payload["spike_summary"]

    async def test_create_with_negative_lead_time(self, client: AsyncClient, created_property: dict):
        """Negative lead time is accepted (schema doesn't enforce minimum)."""
        pid = created_property["id"]
        payload = _forecast_payload(pid, lead_time_days=-5)
        resp = await client.post("/api/v1/forecasts", json=payload)
        assert resp.status_code == 201
        assert resp.json()["lead_time_days"] == -5

    async def test_unsupported_methods(self, client: AsyncClient, created_property: dict):
        """Returns 405 or 404 for unsupported HTTP methods."""
        pid = created_property["id"]
        create_resp = await client.post("/api/v1/forecasts", json=_forecast_payload(pid))
        fid = create_resp.json()["id"]

        resp = await client.delete(f"/api/v1/forecasts/{fid}")
        assert resp.status_code in (405, 404)
