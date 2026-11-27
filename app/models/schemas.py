"""Pydantic schemas and enums for Saans Saathi."""
from enum import Enum
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field, field_validator


class CommuteMode(str, Enum):
    """Commute options available to the user."""
    WALKING = "walking"
    CYCLING = "cycling"
    TWO_WHEELER = "two_wheeler"
    PUBLIC_TRANSPORT = "public_transport"
    AUTO_RICKSHAW = "auto_rickshaw"
    CAR_AC = "car_ac"
    CAR_NON_AC = "car_non_ac"


class Language(str, Enum):
    """Supported languages."""
    EN = "en"
    HI = "hi"


class AQICategory(str, Enum):
    """Air Quality Index categories."""
    GOOD = "Good"
    MODERATE = "Moderate"
    UNHEALTHY_SENSITIVE = "Unhealthy for Sensitive Groups"
    UNHEALTHY = "Unhealthy"
    VERY_UNHEALTHY = "Very Unhealthy"
    HAZARDOUS = "Hazardous"


class FamilyMembers(BaseModel):
    """Family vulnerability profiles."""
    children: bool = False
    elderly: bool = False
    asthma_heart_conditions: bool = False

    @property
    def has_any_vulnerable(self) -> bool:
        """Returns True if any family member has heightened vulnerability."""
        return self.children or self.elderly or self.asthma_heart_conditions


class CitySearchItem(BaseModel):
    """Geocoded city or area result."""
    id: Optional[int] = None
    name: str
    latitude: float
    longitude: float
    country: Optional[str] = None
    admin1: Optional[str] = None  # State / Province


class HourlyForecastPoint(BaseModel):
    """Single hour forecast point."""
    time: str
    pm2_5: float
    us_aqi: int


class AQIReading(BaseModel):
    """Processed air quality reading with category mapping."""
    city: str
    latitude: float
    longitude: float
    pm2_5: float
    pm10: Optional[float] = None
    us_aqi: int
    category: AQICategory
    category_hi: str
    color_hex: str
    health_implications: str
    health_implications_hi: str
    hourly_forecast: List[HourlyForecastPoint] = Field(default_factory=list)
    timestamp: str
    cached: bool = False


class AdvisoryRequest(BaseModel):
    """User input payload for generating a tailored air quality advisory."""
    city: str = Field(..., min_length=1, max_length=100, description="City or area name")
    latitude: float = Field(..., ge=-90.0, le=90.0, description="Latitude")
    longitude: float = Field(..., ge=-180.0, le=180.0, description="Longitude")
    family: FamilyMembers = Field(default_factory=FamilyMembers)
    commute_mode: CommuteMode = CommuteMode.PUBLIC_TRANSPORT
    has_air_purifier: bool = False
    language: Language = Language.EN

    @field_validator("city")
    @classmethod
    def sanitize_city(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("City name cannot be empty")
        return cleaned


class TimeWindowRecommendation(BaseModel):
    """Specific time slot recommendation within a daily routine."""
    time_slot: str
    action: str
    aqi_forecast: Optional[int] = None
    reason: str


class DailyRoutinePlan(BaseModel):
    """Section (a): Personalised low-emission daily routine with best times to go out."""
    summary: str
    best_time_to_go_out: str
    windows: List[TimeWindowRecommendation] = Field(default_factory=list)


class IndoorAirQualityHack(BaseModel):
    """Section (b): Indoor air quality hack tailored to air purifier status."""
    title: str
    description: str
    impact_explanation: str


class SustainableSwap(BaseModel):
    """Section (c): Sustainable swap with quantified impact explanation."""
    title: str
    current_practice: str
    recommended_swap: str
    impact_metric: str
    impact_explanation: str


class AdvisoryResponse(BaseModel):
    """Unified advisory response schema for both Gemini AI and rule-based fallback."""
    city: str
    aqi: int
    pm2_5: float
    category: str
    category_hi: str
    color_hex: str
    source: str = Field(..., description="'gemini' or 'rule_engine'")
    language: Language
    daily_routine: DailyRoutinePlan
    indoor_hacks: List[IndoorAirQualityHack]
    sustainable_swaps: List[SustainableSwap]
    generated_at: str
