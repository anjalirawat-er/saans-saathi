"""Unit tests for AQI service, categorization, and calculations."""
import pytest
import httpx
from app.models.schemas import AQICategory
from app.services.aqi_service import map_aqi_category, AQIService


def test_map_aqi_category_boundaries():
    """Verify all AQI bands and boundary transitions are mapped accurately."""
    # Good: 0 - 50
    cat, cat_hi, color, en, hi = map_aqi_category(0, 5.0)
    assert cat == AQICategory.GOOD
    assert color == "#10B981"
    assert "satisfactory" in en.lower()

    cat, _, _, _, _ = map_aqi_category(50, 12.0)
    assert cat == AQICategory.GOOD

    # Moderate: 51 - 100
    cat, cat_hi, color, en, hi = map_aqi_category(51, 12.1)
    assert cat == AQICategory.MODERATE
    assert color == "#EAB308"
    assert "acceptable" in en.lower()

    cat, _, _, _, _ = map_aqi_category(100, 35.4)
    assert cat == AQICategory.MODERATE

    # Unhealthy for Sensitive Groups: 101 - 150
    cat, cat_hi, color, en, hi = map_aqi_category(101, 35.5)
    assert cat == AQICategory.UNHEALTHY_SENSITIVE
    assert color == "#F97316"
    assert "sensitive groups" in en.lower()

    cat, _, _, _, _ = map_aqi_category(150, 55.4)
    assert cat == AQICategory.UNHEALTHY_SENSITIVE

    # Unhealthy: 151 - 200
    cat, cat_hi, color, en, hi = map_aqi_category(151, 55.5)
    assert cat == AQICategory.UNHEALTHY
    assert color == "#EF4444"
    assert "everyone" in en.lower()

    cat, _, _, _, _ = map_aqi_category(200, 150.4)
    assert cat == AQICategory.UNHEALTHY

    # Very Unhealthy: 201 - 300
    cat, cat_hi, color, en, hi = map_aqi_category(201, 150.5)
    assert cat == AQICategory.VERY_UNHEALTHY
    assert color == "#8B5CF6"
    assert "health alert" in en.lower()

    cat, _, _, _, _ = map_aqi_category(300, 250.4)
    assert cat == AQICategory.VERY_UNHEALTHY

    # Hazardous: 301+
    cat, cat_hi, color, en, hi = map_aqi_category(301, 250.5)
    assert cat == AQICategory.HAZARDOUS
    assert color == "#7F1D1D"
    assert "emergency" in en.lower()

    cat, _, _, _, _ = map_aqi_category(450, 350.0)
    assert cat == AQICategory.HAZARDOUS


@pytest.mark.asyncio
async def test_aqi_service_parses_open_meteo_response():
    """Verify that AQIService correctly processes raw Open-Meteo air quality data."""
    mock_response_payload = {
        "current": {
            "us_aqi": 145,
            "pm2_5": 52.8,
            "pm10": 98.4
        },
        "hourly": {
            "time": ["2026-11-24T00:00", "2026-11-24T01:00", "2026-11-24T02:00"],
            "pm2_5": [45.0, 48.2, 52.8],
            "us_aqi": [124, 131, 145]
        }
    }

    async def mock_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=mock_response_payload)

    mock_transport = httpx.MockTransport(mock_handler)
    mock_client = httpx.AsyncClient(transport=mock_transport)

    service = AQIService(client=mock_client)
    reading = await service.get_air_quality(city="Jaipur", latitude=26.91, longitude=75.78)

    assert reading.city == "Jaipur"
    assert reading.us_aqi == 145
    assert reading.pm2_5 == 52.8
    assert reading.pm10 == 98.4
    assert reading.category == AQICategory.UNHEALTHY_SENSITIVE
    assert len(reading.hourly_forecast) == 3
    assert reading.cached is False

    await mock_client.aclose()


@pytest.mark.asyncio
async def test_aqi_service_geocoding():
    """Verify city search geocoding properly maps results."""
    mock_payload = {
        "results": [
            {
                "id": 1273294,
                "name": "Delhi",
                "latitude": 28.65,
                "longitude": 77.23,
                "country": "India",
                "admin1": "Delhi"
            }
        ]
    }

    async def mock_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=mock_payload)

    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(mock_handler))
    service = AQIService(client=mock_client)

    results = await service.search_cities("delhi")
    assert len(results) == 1
    assert results[0].name == "Delhi"
    assert results[0].latitude == 28.65
    assert results[0].country == "India"

    await mock_client.aclose()
