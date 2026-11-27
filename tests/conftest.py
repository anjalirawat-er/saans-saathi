"""Shared pytest fixtures for Saans Saathi test suite."""
import pytest
from app.models.schemas import (
    AdvisoryRequest,
    AQIReading,
    AQICategory,
    CommuteMode,
    FamilyMembers,
    HourlyForecastPoint,
    Language,
)


@pytest.fixture
def sample_aqi_reading() -> AQIReading:
    """Fixture providing a realistic AQI reading for tests."""
    return AQIReading(
        city="Delhi",
        latitude=28.61,
        longitude=77.20,
        pm2_5=85.4,
        pm10=160.0,
        us_aqi=166,
        category=AQICategory.UNHEALTHY,
        category_hi="अस्वस्थ (Unhealthy)",
        color_hex="#EF4444",
        health_implications="Everyone may begin to experience health effects.",
        health_implications_hi="सभी के स्वास्थ्य पर असर पड़ सकता है।",
        hourly_forecast=[
            HourlyForecastPoint(time="2026-11-24T06:00", pm2_5=120.0, us_aqi=184),
            HourlyForecastPoint(time="2026-11-24T09:00", pm2_5=95.0, us_aqi=172),
            HourlyForecastPoint(time="2026-11-24T12:00", pm2_5=60.0, us_aqi=153),
            HourlyForecastPoint(time="2026-11-24T15:00", pm2_5=55.0, us_aqi=151),
            HourlyForecastPoint(time="2026-11-24T18:00", pm2_5=88.0, us_aqi=168),
            HourlyForecastPoint(time="2026-11-24T21:00", pm2_5=110.0, us_aqi=179),
        ],
        timestamp="2026-11-24T07:00:00Z",
        cached=False,
    )


@pytest.fixture
def sample_request() -> AdvisoryRequest:
    """Fixture providing a standard user advisory request."""
    return AdvisoryRequest(
        city="Delhi",
        latitude=28.6139,
        longitude=77.2090,
        family=FamilyMembers(
            children=True,
            elderly=True,
            asthma_heart_conditions=True,
        ),
        commute_mode=CommuteMode.TWO_WHEELER,
        has_air_purifier=False,
        language=Language.EN,
    )
