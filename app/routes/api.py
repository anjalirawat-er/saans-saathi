"""REST API routes for Saans Saathi."""
from typing import List, Optional
from fastapi import APIRouter, Request, Query, HTTPException, status
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.config import settings
from app.models.schemas import (
    AdvisoryRequest,
    AdvisoryResponse,
    AQIReading,
    CitySearchItem,
)
from app.services.aqi_service import aqi_service
from app.services.gemini_service import gemini_service

# Shared rate limiter
limiter = Limiter(key_func=get_remote_address)
router = APIRouter()


@router.get("/health", tags=["System"])
async def health_check():
    """Service health and readiness check."""
    return {
        "status": "healthy",
        "service": "Saans Saathi API",
        "model_configured": settings.GEMINI_MODEL,
        "has_gemini_key": bool(settings.GEMINI_API_KEY),
    }


@router.get(
    "/api/cities",
    response_model=List[CitySearchItem],
    tags=["Air Quality"],
    summary="Search for cities or geographic areas",
)
async def search_cities(
    query: str = Query(..., min_length=2, max_length=100, description="City name to search")
):
    """Search cities using Open-Meteo geocoding."""
    results = await aqi_service.search_cities(query)
    return results


@router.get(
    "/api/aqi",
    response_model=AQIReading,
    tags=["Air Quality"],
    summary="Fetch current and hourly AQI for coordinates",
)
@limiter.limit(lambda: settings.RATE_LIMIT_AQI)
async def get_air_quality(
    request: Request,
    city: str = Query(..., min_length=1, max_length=100, description="City name"),
    lat: float = Query(..., ge=-90.0, le=90.0, description="Latitude"),
    lon: float = Query(..., ge=-180.0, le=180.0, description="Longitude"),
):
    """
    Fetch current AQI, PM2.5, and hourly forecast.
    Responses are cached in-memory for 10 minutes based on coordinates.
    """
    try:
        reading = await aqi_service.get_air_quality(city=city, latitude=lat, longitude=lon)
        return reading
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Unable to retrieve air quality data: {str(exc)}",
        )


@router.post(
    "/api/advisory",
    response_model=AdvisoryResponse,
    tags=["Advisory"],
    summary="Generate personalized air quality routine and hacks",
)
@limiter.limit(lambda: settings.RATE_LIMIT_ADVISORY)
async def create_advisory(
    request: Request,
    body: AdvisoryRequest,
):
    """
    Generate tailored routine, indoor hacks, and sustainable swaps.
    Leverages Gemini AI with automatic fallback to the clinical rule-based engine.
    """
    try:
        # Fetch current AQI (uses 10-minute cache)
        aqi_data = await aqi_service.get_air_quality(
            city=body.city, latitude=body.latitude, longitude=body.longitude
        )

        # Generate advisory via Gemini or fallback engine
        advisory = await gemini_service.generate_advisory(body, aqi_data)
        return advisory
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error generating advisory: {str(exc)}",
        )
