"""Tests for the Properties API endpoints."""

import uuid
from unittest.mock import patch, AsyncMock

import pytest
from httpx import AsyncClient


# ===========================================================================
# GET /api/v1/properties — list properties
# ===========================================================================

class TestListProperties:
    """Tests for listing hotel properties."""

    async def test_list_empty(self, client: AsyncClient):
        """Returns an empty list when no properties exist."""
        resp = await client.get("/api/v1/properties")
        assert resp.status_code == 200
        assert resp.json() == []

    async def test_list_with_data(self, client: AsyncClient, created_property: dict):
        """Returns properties after creating one."""
        resp = await client.get("/api/v1/properties")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 1
        assert data[0]["name"] == "The Taj Mahal Palace"
        assert data[0]["city"] == "Mumbai"

    async def test_list_multiple(self, client: AsyncClient, sample_property_data: dict):
        """Returns all created properties."""
        # Create two properties
        p1_data = {**sample_property_data, "name": "Property Alpha", "city": "Mumbai"}
        p2_data = {**sample_property_data, "name": "Property Beta", "city": "Delhi"}
        await client.post("/api/v1/properties", json=p1_data)
        await client.post("/api/v1/properties", json=p2_data)

        resp = await client.get("/api/v1/properties")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 2

    async def test_list_filter_by_city(self, client: AsyncClient, sample_property_data: dict):
        """Filters properties by city (case-insensitive)."""
        await client.post("/api/v1/properties", json={**sample_property_data, "name": "Mumbai Hotel", "city": "Mumbai"})
        await client.post("/api/v1/properties", json={**sample_property_data, "name": "Delhi Hotel", "city": "Delhi"})

        resp = await client.get("/api/v1/properties", params={"city": "mumbai"})
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 1
        assert data[0]["city"] == "Mumbai"

    async def test_list_filter_by_active(self, client: AsyncClient, sample_property_data: dict):
        """Filters properties by is_active flag."""
        await client.post("/api/v1/properties", json={**sample_property_data, "name": "Active Hotel"})
        await client.post("/api/v1/properties", json={**sample_property_data, "name": "Inactive Hotel", "is_active": False})

        resp = await client.get("/api/v1/properties", params={"is_active": True})
        assert resp.status_code == 200
        data = resp.json()
        assert all(p["is_active"] is True for p in data)

    async def test_list_pagination(self, client: AsyncClient, sample_property_data: dict):
        """Respects page and page_size query parameters."""
        for i in range(5):
            await client.post(
                "/api/v1/properties",
                json={**sample_property_data, "name": f"Hotel {i}", "city": "Mumbai"},
            )

        resp = await client.get("/api/v1/properties", params={"page": 1, "page_size": 2})
        assert resp.status_code == 200
        assert len(resp.json()) == 2

    async def test_list_response_shape(self, client: AsyncClient, created_property: dict):
        """Each property in the list has the expected fields."""
        resp = await client.get("/api/v1/properties")
        data = resp.json()
        prop = data[0]

        expected_fields = {
            "id", "name", "brand", "chain_group", "city", "state", "country",
            "latitude", "longitude", "tier", "total_rooms", "room_categories",
            "avg_room_rate", "star_rating", "timezone", "is_active",
            "created_at", "updated_at",
        }
        assert set(prop.keys()) == expected_fields


# ===========================================================================
# POST /api/v1/properties — create property
# ===========================================================================

class TestCreateProperty:
    """Tests for creating a new property."""

    async def test_create_success(self, client: AsyncClient, sample_property_data: dict):
        """Creates a property and returns it with an id."""
        resp = await client.post("/api/v1/properties", json=sample_property_data)
        assert resp.status_code == 201
        data = resp.json()
        assert data["name"] == sample_property_data["name"]
        assert data["city"] == sample_property_data["city"]
        assert data["total_rooms"] == sample_property_data["total_rooms"]
        assert data["star_rating"] == 5
        assert data["is_active"] is True
        # Should have been assigned a UUID
        assert uuid.UUID(data["id"])
        # Timestamps should be populated
        assert data["created_at"]
        assert data["updated_at"]

    async def test_create_requires_name(self, client: AsyncClient):
        """Returns 422 when required field 'name' is missing."""
        resp = await client.post("/api/v1/properties", json={"city": "Mumbai", "state": "MH", "total_rooms": 100})
        assert resp.status_code == 422

    async def test_create_requires_city(self, client: AsyncClient):
        """Returns 422 when required field 'city' is missing."""
        resp = await client.post("/api/v1/properties", json={"name": "Test Hotel", "state": "MH", "total_rooms": 100})
        assert resp.status_code == 422

    async def test_create_requires_state(self, client: AsyncClient):
        """Returns 422 when required field 'state' is missing."""
        resp = await client.post("/api/v1/properties", json={"name": "Test Hotel", "city": "Mumbai", "total_rooms": 100})
        assert resp.status_code == 422

    async def test_create_requires_total_rooms(self, client: AsyncClient):
        """Returns 422 when required field 'total_rooms' is missing."""
        resp = await client.post("/api/v1/properties", json={"name": "Test Hotel", "city": "Mumbai", "state": "MH"})
        assert resp.status_code == 422

    async def test_create_with_minimal_fields(self, client: AsyncClient):
        """Creates a property with only required fields."""
        data = {"name": "Budget Inn", "city": "Goa", "state": "Goa", "total_rooms": 20}
        resp = await client.post("/api/v1/properties", json=data)
        assert resp.status_code == 201
        assert resp.json()["name"] == "Budget Inn"
        assert resp.json()["country"] == "India"  # default
        assert resp.json()["timezone"] == "Asia/Kolkata"  # default

    async def test_create_defaults_is_active(self, client: AsyncClient, sample_property_data: dict):
        """Newly created property defaults to active."""
        resp = await client.post("/api/v1/properties", json=sample_property_data)
        assert resp.json()["is_active"] is True

    async def test_create_with_optional_fields(self, client: AsyncClient, sample_property_data: dict):
        """All optional fields are persisted correctly."""
        data = {
            **sample_property_data,
            "brand": "Luxury Collection",
            "chain_group": "Marriott",
            "latitude": 19.0760,
            "longitude": 72.8777,
            "tier": "upper-upscale",
            "avg_room_rate": 12000.0,
            "room_categories": {"deluxe": 50, "suite": 20},
        }
        resp = await client.post("/api/v1/properties", json=data)
        assert resp.status_code == 201
        result = resp.json()
        assert result["brand"] == "Luxury Collection"
        assert result["chain_group"] == "Marriott"
        assert result["latitude"] == 19.0760
        assert result["tier"] == "upper-upscale"
        assert result["avg_room_rate"] == 12000.0
        assert result["room_categories"] == {"deluxe": 50, "suite": 20}


# ===========================================================================
# GET /api/v1/properties/{id} — get single property
# ===========================================================================

class TestGetProperty:
    """Tests for retrieving a single property."""

    async def test_get_existing(self, client: AsyncClient, created_property: dict):
        """Returns the property for a valid ID."""
        pid = created_property["id"]
        resp = await client.get(f"/api/v1/properties/{pid}")
        assert resp.status_code == 200
        data = resp.json()
        assert data["id"] == pid
        assert data["name"] == created_property["name"]

    async def test_get_nonexistent(self, client: AsyncClient):
        """Returns 404 for a non-existent property ID."""
        fake_id = "00000000-0000-0000-0000-000000000000"
        resp = await client.get(f"/api/v1/properties/{fake_id}")
        assert resp.status_code == 404

    async def test_get_invalid_id_format(self, client: AsyncClient):
        """Returns 400 when the ID is not a valid UUID."""
        resp = await client.get("/api/v1/properties/not-a-uuid")
        assert resp.status_code == 400
        assert "Invalid property ID format" in resp.text


# ===========================================================================
# PATCH /api/v1/properties/{id} — update property
# ===========================================================================

class TestUpdateProperty:
    """Tests for updating a property."""

    async def test_update_name(self, client: AsyncClient, created_property: dict):
        """Updates a single field (name)."""
        pid = created_property["id"]
        resp = await client.patch(f"/api/v1/properties/{pid}", json={"name": "Renamed Hotel"})
        assert resp.status_code == 200
        assert resp.json()["name"] == "Renamed Hotel"
        # Other fields unchanged
        assert resp.json()["city"] == "Mumbai"

    async def test_update_multiple_fields(self, client: AsyncClient, created_property: dict):
        """Updates multiple fields at once."""
        pid = created_property["id"]
        updates = {"avg_room_rate": 55000.0, "star_rating": 4, "tier": "upper-luxury"}
        resp = await client.patch(f"/api/v1/properties/{pid}", json=updates)
        assert resp.status_code == 200
        data = resp.json()
        assert data["avg_room_rate"] == 55000.0
        assert data["star_rating"] == 4
        assert data["tier"] == "upper-luxury"

    async def test_update_is_active(self, client: AsyncClient, created_property: dict):
        """Toggles the is_active flag."""
        pid = created_property["id"]
        resp = await client.patch(f"/api/v1/properties/{pid}", json={"is_active": False})
        assert resp.status_code == 200
        assert resp.json()["is_active"] is False

    async def test_update_nonexistent(self, client: AsyncClient):
        """Returns 404 when updating a non-existent property."""
        fake_id = "00000000-0000-0000-0000-000000000000"
        resp = await client.patch(f"/api/v1/properties/{fake_id}", json={"name": "Ghost"})
        assert resp.status_code == 404

    async def test_update_invalid_id(self, client: AsyncClient):
        """Returns 400 when the ID is not a valid UUID."""
        resp = await client.patch("/api/v1/properties/bad-uuid", json={"name": "X"})
        assert resp.status_code == 400

    async def test_update_empty_body(self, client: AsyncClient, created_property: dict):
        """Sending an empty update body returns the property unchanged."""
        pid = created_property["id"]
        resp = await client.patch(f"/api/v1/properties/{pid}", json={})
        assert resp.status_code == 200
        assert resp.json()["name"] == created_property["name"]

    async def test_update_updates_timestamp(self, client: AsyncClient, created_property: dict):
        """The updated_at timestamp changes after an update."""
        pid = created_property["id"]
        original = created_property["updated_at"]
        resp = await client.patch(f"/api/v1/properties/{pid}", json={"name": "Updated"})
        assert resp.json()["updated_at"] != original


# ===========================================================================
# GET /api/v1/properties/{id}/dashboard — property dashboard
# ===========================================================================

class TestDashboard:
    """Tests for the property dashboard endpoint."""

    async def test_dashboard_success(self, client: AsyncClient, created_property: dict):
        """Returns dashboard data for an existing property."""
        pid = created_property["id"]
        resp = await client.get(f"/api/v1/properties/{pid}/dashboard")
        assert resp.status_code == 200
        data = resp.json()
        # Dashboard shape
        assert "property" in data
        assert "forecast" in data
        assert "alerts" in data
        assert "signal_summary" in data
        assert data["property"]["id"] == pid

    async def test_dashboard_has_signal_summary(self, client: AsyncClient, created_property: dict):
        """Dashboard includes a signal summary for the property's city."""
        pid = created_property["id"]
        resp = await client.get(f"/api/v1/properties/{pid}/dashboard")
        summary = resp.json()["signal_summary"]
        assert summary["city"] == "Mumbai"
        assert "total_signals" in summary
        assert "by_category" in summary

    async def test_dashboard_nonexistent(self, client: AsyncClient):
        """Returns 404 for a non-existent property."""
        fake_id = "00000000-0000-0000-0000-000000000000"
        resp = await client.get(f"/api/v1/properties/{fake_id}/dashboard")
        assert resp.status_code == 404

    async def test_dashboard_invalid_id(self, client: AsyncClient):
        """Returns 400 for an invalid UUID."""
        resp = await client.get("/api/v1/properties/bad-id/dashboard")
        assert resp.status_code == 400


# ===========================================================================
# POST /api/v1/properties/{id}/generate-forecast — ML forecast
# ===========================================================================

class TestGenerateForecast:
    """Tests for the forecast generation endpoint."""

    async def test_generate_forecast_success(
        self, client: AsyncClient, created_property: dict,
    ):
        """Generates a forecast for an existing property."""
        pid = created_property["id"]

        with patch(
            "app.services.forecast_service.ForecastService.generate_forecast",
            new_callable=AsyncMock,
        ) as mock_generate:
            mock_generate.return_value = {
                "property_id": pid,
                "city": "Mumbai",
                "forecast_horizon_days": 30,
                "baseline_occupancy_pct": 65.0,
                "avg_predicted_occupancy": 72.3,
                "peak_predicted_occupancy": 95.9,
                "surge_count": 2,
                "surge_alerts": [
                    {
                        "spike_summary": "Mumbai sees a 29% surge May 30-31",
                        "confidence_level": "high",
                        "confidence_pct": 78.0,
                        "confidence_reason": "Strong signal correlation",
                        "timing_window": {
                            "start": "2026-05-30T00:00:00",
                            "peak": "2026-05-30T00:00:00",
                            "end": "2026-05-31T00:00:00",
                            "lead_time_days": 4,
                        },
                        "expected_occupancy_lift_pct": 29.0,
                        "expected_occupancy_peak_pct": 95.9,
                        "baseline_occupancy_pct": 65.0,
                        "cause_breakdown": [
                            {"signal_name": "Mumbai IPL Match", "weight": "0.6", "details": "Cricket event"},
                        ],
                        "recommended_actions": [
                            {"category": "pricing", "action_text": "Increase rates 10-15%", "priority": 1},
                            {"category": "staffing", "action_text": "Schedule extra shifts", "priority": 2},
                        ],
                        "explanation": "Mumbai forecast to see a 29% occupancy surge",
                    },
                ],
                "forecast_timeseries": [],
                "generated_at": "2026-05-26T12:00:00",
            }

            resp = await client.post(f"/api/v1/properties/{pid}/generate-forecast")
            assert resp.status_code == 200
            data = resp.json()
            assert data["property_id"] == pid
            assert data["forecasts_created"] == 1
            assert len(data["forecast_ids"]) == 1
            assert uuid.UUID(data["forecast_ids"][0])
            assert data["pipeline_result"]["surge_count"] == 2

    async def test_generate_forecast_persists_actions(
        self, client: AsyncClient, created_property: dict,
    ):
        """Forecasts and actions are persisted to the database."""
        pid = created_property["id"]

        with patch(
            "app.services.forecast_service.ForecastService.generate_forecast",
            new_callable=AsyncMock,
        ) as mock_generate:
            mock_generate.return_value = {
                "property_id": pid,
                "city": "Mumbai",
                "forecast_horizon_days": 30,
                "baseline_occupancy_pct": 65.0,
                "avg_predicted_occupancy": 72.3,
                "peak_predicted_occupancy": 95.9,
                "surge_count": 1,
                "surge_alerts": [
                    {
                        "spike_summary": "Weekend surge alert",
                        "confidence_level": "medium",
                        "confidence_pct": 60.0,
                        "confidence_reason": "Moderate signal strength",
                        "timing_window": {
                            "start": "2026-06-06T00:00:00",
                            "peak": "2026-06-07T00:00:00",
                            "end": "2026-06-08T00:00:00",
                            "lead_time_days": 10,
                        },
                        "expected_occupancy_lift_pct": 18.0,
                        "expected_occupancy_peak_pct": 83.0,
                        "baseline_occupancy_pct": 65.0,
                        "cause_breakdown": [],
                        "recommended_actions": [
                            {"category": "pricing", "action_text": "Adjust rates", "priority": 1},
                            {"category": "guest_service", "action_text": "Prepare welcome kits", "priority": 3},
                        ],
                        "explanation": "Weekend surge expected",
                    },
                ],
                "forecast_timeseries": [],
                "generated_at": "2026-05-26T12:00:00",
            }

            resp = await client.post(f"/api/v1/properties/{pid}/generate-forecast")
            assert resp.status_code == 200

            # Now fetch the forecast via the forecasts API to verify persistence
            forecast_id = resp.json()["forecast_ids"][0]
            fc_resp = await client.get(f"/api/v1/forecasts/{forecast_id}")
            assert fc_resp.status_code == 200
            fc_data = fc_resp.json()
            fc = fc_data.get("forecast", fc_data)

            assert fc["spike_summary"] == "Weekend surge alert"
            assert fc["confidence_level"] == "medium"
            assert fc["confidence_pct"] == 60.0
            assert fc["lead_time_days"] == 10
            assert fc["expected_occupancy_lift_pct"] == 18.0

            # Verify actions were persisted
            actions = fc_data.get("actions", [])
            assert len(actions) == 2
            categories = {a["category"] for a in actions}
            assert "pricing" in categories
            assert "guest_service" in categories

    async def test_generate_forecast_nonexistent(self, client: AsyncClient):
        """Returns 404 for a non-existent property."""
        fake_id = "00000000-0000-0000-0000-000000000000"
        resp = await client.post(f"/api/v1/properties/{fake_id}/generate-forecast")
        assert resp.status_code == 404

    async def test_generate_forecast_invalid_id(self, client: AsyncClient):
        """Returns 400 for an invalid UUID."""
        resp = await client.post("/api/v1/properties/bad-id/generate-forecast")
        assert resp.status_code == 400


# ===========================================================================
# Error handling & edge cases
# ===========================================================================

class TestErrorHandling:
    """Tests for error handling and edge cases."""

    async def test_health_check(self, client: AsyncClient):
        """The /health endpoint works regardless of DB state (test overrides it)."""
        resp = await client.get("/health")
        assert resp.status_code == 200

    async def test_unsupported_methods(self, client: AsyncClient):
        """Returns 405 for unsupported HTTP methods."""
        resp = await client.delete("/api/v1/properties/some-id")
        assert resp.status_code in (405, 404)

    async def test_create_duplicate_name_allowed(self, client: AsyncClient, sample_property_data: dict):
        """Duplicate names are allowed (no unique constraint on name)."""
        await client.post("/api/v1/properties", json=sample_property_data)
        resp = await client.post("/api/v1/properties", json=sample_property_data)
        assert resp.status_code == 201  # Should succeed

    async def test_create_invalid_star_rating(self, client: AsyncClient, sample_property_data: dict):
        """Returns 422 if star_rating is out of range."""
        data = {**sample_property_data, "star_rating": 10}
        resp = await client.post("/api/v1/properties", json=data)
        assert resp.status_code == 422
