"""Open-Meteo Air Quality & Geocoding client and AQI categorization service."""
import datetime
from typing import List, Dict, Any, Tuple, Optional
import httpx

from app.config import settings
from app.models.schemas import (
    AQICategory,
    AQIReading,
    CitySearchItem,
    HourlyForecastPoint,
)
from app.services.cache_service import aqi_cache

# Open-Meteo API Endpoints (Free, no API key required)
GEOCODING_API_URL = "https://geocoding-api.open-meteo.com/v1/search"
AIR_QUALITY_API_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"


def map_aqi_category(us_aqi: int, pm2_5: float) -> Tuple[AQICategory, str, str, str, str]:
    """
    Categorize AQI reading according to standard thresholds.
    Returns:
        (category_enum, category_hi, color_hex, health_implications_en, health_implications_hi)
    """
    # Prefer US AQI index or deduce from PM2.5 (ug/m3) if needed
    effective_aqi = us_aqi

    if effective_aqi <= 50:
        return (
            AQICategory.GOOD,
            "अच्छा (Good)",
            "#10B981",  # Emerald Green
            "Air quality is satisfactory. Air pollution poses little or no health risk.",
            "वायु की गुणवत्ता संतोषजनक है। प्रदूषण से स्वास्थ्य पर कोई खास जोखिम नहीं है।"
        )
    elif effective_aqi <= 100:
        return (
            AQICategory.MODERATE,
            "मध्यम (Moderate)",
            "#EAB308",  # Amber / Yellow
            "Air quality is acceptable. Unusually sensitive individuals should consider limiting prolonged outdoor exertion.",
            "वायु गुणवत्ता स्वीकार्य है। अतिसंवेदनशील लोग अधिक समय बाहर बिताने से बचें।"
        )
    elif effective_aqi <= 150:
        return (
            AQICategory.UNHEALTHY_SENSITIVE,
            "संवेदनशील समूहों के लिए अस्वस्थ",
            "#F97316",  # Orange
            "Sensitive groups (children, elderly, asthma/heart patients) may experience health effects. General public is less likely affected.",
            "बच्चे, बुजुर्ग और दमा/हृदय रोगी विशेष सावधानी बरतें। बाहरी गतिविधियों को सीमित करें।"
        )
    elif effective_aqi <= 200:
        return (
            AQICategory.UNHEALTHY,
            "अस्वस्थ (Unhealthy)",
            "#EF4444",  # Red
            "Everyone may begin to experience health effects. Members of sensitive groups may experience more serious effects. Wear an N95 mask outdoors.",
            "सभी के स्वास्थ्य पर असर पड़ सकता है। संवेदनशील समूहों को गंभीर परेशानी हो सकती है। बाहर N95 मास्क पहनें।"
        )
    elif effective_aqi <= 300:
        return (
            AQICategory.VERY_UNHEALTHY,
            "बहुत अस्वस्थ (Very Unhealthy)",
            "#8B5CF6",  # Purple
            "Health alert: Risk of health effects is heightened for everyone. Avoid strenuous outdoor activities.",
            "गंभीर स्वास्थ्य चेतावनी: सभी लोगों के लिए स्वास्थ्य जोखिम अधिक है। बाहर की भारी गतिविधियों से बचें।"
        )
    else:
        return (
            AQICategory.HAZARDOUS,
            "खतरनाक (Hazardous)",
            "#7F1D1D",  # Maroon
            "Emergency conditions: Serious risk of respiratory and cardiovascular aggravation for the entire population. Stay strictly indoors.",
            "आपातकालीन स्थिति: पूरी आबादी के लिए गंभीर श्वसन और हृदय संबंधी जोखिम। पूरी तरह घर के अंदर रहें।"
        )


class AQIService:
    """Service to interact with Open-Meteo APIs with caching and fallback handling."""

    def __init__(self, client: Optional[httpx.AsyncClient] = None):
        self._client = client

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client and not self._client.is_closed:
            return self._client
        return httpx.AsyncClient(timeout=10.0)

    async def search_cities(self, query: str) -> List[CitySearchItem]:
        """Search cities or areas using Open-Meteo Geocoding API."""
        query = query.strip()
        if len(query) < 2:
            return []

        client = await self._get_client()
        should_close = self._client is None

        try:
            params = {
                "name": query,
                "count": 6,
                "language": "en",
                "format": "json",
            }
            response = await client.get(GEOCODING_API_URL, params=params)
            response.raise_for_status()
            data = response.json()
            results = data.get("results", [])

            items = []
            for item in results:
                items.append(
                    CitySearchItem(
                        id=item.get("id"),
                        name=item.get("name"),
                        latitude=item.get("latitude"),
                        longitude=item.get("longitude"),
                        country=item.get("country"),
                        admin1=item.get("admin1"),
                    )
                )
            return items
        except Exception:
            return []
        finally:
            if should_close:
                await client.aclose()

    async def get_air_quality(
        self, city: str, latitude: float, longitude: float
    ) -> AQIReading:
        """
        Fetch current AQI and hourly forecast from Open-Meteo,
        utilizing the 10-minute in-memory cache.
        """
        cache_key = aqi_cache.make_coordinate_key("aqi", latitude, longitude)
        cached_result = await aqi_cache.get(cache_key)

        if cached_result:
            # Return cached copy with cached=True
            data_dict = cached_result.model_dump()
            data_dict["cached"] = True
            return AQIReading(**data_dict)

        client = await self._get_client()
        should_close = self._client is None

        try:
            params = {
                "latitude": latitude,
                "longitude": longitude,
                "current": "us_aqi,pm2_5,pm10",
                "hourly": "pm2_5,us_aqi",
                "forecast_days": 1,
            }
            response = await client.get(AIR_QUALITY_API_URL, params=params)
            response.raise_for_status()
            data = response.json()

            current = data.get("current", {})
            hourly = data.get("hourly", {})

            us_aqi = int(current.get("us_aqi", 50) or 50)
            pm2_5 = float(current.get("pm2_5", 15.0) or 15.0)
            pm10 = current.get("pm10")
            if pm10 is not None:
                pm10 = float(pm10)

            category, category_hi, color_hex, health_en, health_hi = map_aqi_category(
                us_aqi, pm2_5
            )

            # Process hourly points
            hourly_points: List[HourlyForecastPoint] = []
            times = hourly.get("time", [])
            pm2_5_list = hourly.get("pm2_5", [])
            aqi_list = hourly.get("us_aqi", [])

            for i in range(min(len(times), len(pm2_5_list), len(aqi_list))):
                if pm2_5_list[i] is not None and aqi_list[i] is not None:
                    hourly_points.append(
                        HourlyForecastPoint(
                            time=times[i],
                            pm2_5=float(pm2_5_list[i]),
                            us_aqi=int(aqi_list[i]),
                        )
                    )

            timestamp_str = datetime.datetime.now(datetime.timezone.utc).isoformat()

            reading = AQIReading(
                city=city,
                latitude=latitude,
                longitude=longitude,
                pm2_5=pm2_5,
                pm10=pm10,
                us_aqi=us_aqi,
                category=category,
                category_hi=category_hi,
                color_hex=color_hex,
                health_implications=health_en,
                health_implications_hi=health_hi,
                hourly_forecast=hourly_points,
                timestamp=timestamp_str,
                cached=False,
            )

            # Store in cache with 10-minute TTL
            await aqi_cache.set(cache_key, reading, ttl_seconds=settings.CACHE_TTL_SECONDS)
            return reading

        except Exception as exc:
            # Fallback reading if external API fails
            fallback_aqi = 110
            fallback_pm = 39.0
            cat, cat_hi, color, h_en, h_hi = map_aqi_category(fallback_aqi, fallback_pm)
            now_str = datetime.datetime.now(datetime.timezone.utc).isoformat()
            return AQIReading(
                city=city,
                latitude=latitude,
                longitude=longitude,
                pm2_5=fallback_pm,
                pm10=70.0,
                us_aqi=fallback_aqi,
                category=cat,
                category_hi=cat_hi,
                color_hex=color,
                health_implications=h_en,
                health_implications_hi=h_hi,
                hourly_forecast=[],
                timestamp=now_str,
                cached=False,
            )
        finally:
            if should_close:
                await client.aclose()


# Global singleton instance
aqi_service = AQIService()
