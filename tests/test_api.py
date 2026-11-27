"""Integration tests for FastAPI endpoints with mocked external calls and rate limits."""
import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from fastapi.testclient import TestClient

from app.main import app
from app.config import settings
from app.models.schemas import AQIReading, AQICategory, CitySearchItem
from app.services.cache_service import aqi_cache


@pytest.fixture(autouse=True)
async def clear_cache_before_each_test():
    """Ensure in-memory cache is clean between tests."""
    await aqi_cache.clear()
    yield
    await aqi_cache.clear()


@pytest.fixture
def client():
    """FastAPI TestClient fixture."""
    return TestClient(app)


def test_health_endpoint(client: TestClient):
    """Verify service health endpoint."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert "Saans Saathi" in data["service"]
    assert "model_configured" in data


def test_search_cities_endpoint(client: TestClient):
    """Verify /api/cities returns geocoded results."""
    mock_results = [
        CitySearchItem(
            name="Delhi",
            latitude=28.6139,
            longitude=77.2090,
            country="India",
            admin1="Delhi",
        )
    ]

    with patch("app.routes.api.aqi_service.search_cities", new_callable=AsyncMock) as mock_search:
        mock_search.return_value = mock_results
        response = client.get("/api/cities?query=Delhi")
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1
        assert data[0]["name"] == "Delhi"
        assert data[0]["latitude"] == 28.6139


def test_get_aqi_endpoint(client: TestClient, sample_aqi_reading: AQIReading):
    """Verify /api/aqi retrieves and returns processed air quality reading."""
    with patch("app.routes.api.aqi_service.get_air_quality", new_callable=AsyncMock) as mock_get_aqi:
        mock_get_aqi.return_value = sample_aqi_reading
        response = client.get("/api/aqi?city=Delhi&lat=28.61&lon=77.20")
        assert response.status_code == 200
        data = response.json()
        assert data["city"] == "Delhi"
        assert data["us_aqi"] == 166
        assert data["category"] == AQICategory.UNHEALTHY.value
        assert "pm2_5" in data


def test_create_advisory_gemini_fallback(client: TestClient, sample_aqi_reading: AQIReading):
    """
    Verify /api/advisory falls back to rule_engine when Gemini API is unavailable or fails.
    """
    payload = {
        "city": "Lucknow",
        "latitude": 26.84,
        "longitude": 80.94,
        "family": {
            "children": True,
            "elderly": False,
            "asthma_heart_conditions": True
        },
        "commute_mode": "public_transport",
        "has_air_purifier": False,
        "language": "en"
    }

    with patch("app.routes.api.aqi_service.get_air_quality", new_callable=AsyncMock) as mock_aqi:
        mock_aqi.return_value = sample_aqi_reading

        # Force Gemini to raise an exception to test seamless fallback
        with patch("app.services.gemini_service.gemini_service._get_client", return_value=None):
            response = client.post("/api/advisory", json=payload)
            assert response.status_code == 200
            data = response.json()
            assert data["city"] == "Lucknow"
            assert data["source"] == "rule_engine"
            assert "daily_routine" in data
            assert "indoor_hacks" in data
            assert "sustainable_swaps" in data
            assert len(data["indoor_hacks"]) >= 3


def test_create_advisory_hindi(client: TestClient, sample_aqi_reading: AQIReading):
    """Verify /api/advisory produces proper response in Hindi."""
    payload = {
        "city": "Varanasi",
        "latitude": 25.31,
        "longitude": 82.97,
        "family": {
            "children": True,
            "elderly": True,
            "asthma_heart_conditions": False
        },
        "commute_mode": "two_wheeler",
        "has_air_purifier": True,
        "language": "hi"
    }

    with patch("app.routes.api.aqi_service.get_air_quality", new_callable=AsyncMock) as mock_aqi:
        mock_aqi.return_value = sample_aqi_reading

        response = client.post("/api/advisory", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert data["language"] == "hi"
        assert len(data["indoor_hacks"]) >= 3


def test_rate_limiting_deterministic(client: TestClient, sample_aqi_reading: AQIReading):
    """
    Verify rate limiting using a deterministic low limit configured for testing.
    Request 1: 200 OK
    Request 2: 200 OK
    Request 3: 429 Too Many Requests
    """
    original_limit = settings.RATE_LIMIT_AQI
    settings.RATE_LIMIT_AQI = "2/minute"

    try:
        with patch("app.routes.api.aqi_service.get_air_quality", new_callable=AsyncMock) as mock_aqi:
            mock_aqi.return_value = sample_aqi_reading

            # Request 1
            res1 = client.get("/api/aqi?city=Delhi&lat=28.61&lon=77.20")
            assert res1.status_code == 200

            # Request 2
            res2 = client.get("/api/aqi?city=Delhi&lat=28.61&lon=77.20")
            assert res2.status_code == 200

            # Request 3 - should exceed 2/minute
            res3 = client.get("/api/aqi?city=Delhi&lat=28.61&lon=77.20")
            assert res3.status_code == 429
            assert "Too Many Requests" in res3.text or "rate limit" in res3.text.lower()
    finally:
        # Restore configuration
        settings.RATE_LIMIT_AQI = original_limit
