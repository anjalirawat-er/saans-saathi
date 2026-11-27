"""Gemini AI advisory generation service with automatic fallback to rule engine."""
import asyncio
import datetime
import json
import logging
import re
from typing import Optional, Dict, Any

from google import genai
from google.genai import types

from app.config import settings
from app.models.schemas import (
    AdvisoryRequest,
    AdvisoryResponse,
    AQIReading,
    DailyRoutinePlan,
    IndoorAirQualityHack,
    SustainableSwap,
    TimeWindowRecommendation,
)
from app.prompts.advisory_prompts import SYSTEM_INSTRUCTION, build_advisory_prompt
from app.services.rule_engine import generate_rule_advisory

logger = logging.getLogger(__name__)


def _clean_json_text(text: str) -> str:
    """Strip markdown code fence blocks if returned by the LLM."""
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)
    return text.strip()


class GeminiAdvisoryService:
    """Service to interact with Gemini API and manage fallbacks."""

    def __init__(self, api_key: Optional[str] = None, model_name: Optional[str] = None):
        self.api_key = api_key or settings.GEMINI_API_KEY
        self.model_name = model_name or settings.GEMINI_MODEL
        self._client: Optional[genai.Client] = None

    def _get_client(self) -> Optional[genai.Client]:
        if not self.api_key:
            return None
        if self._client is None:
            self._client = genai.Client(api_key=self.api_key)
        return self._client

    async def generate_advisory(
        self, request: AdvisoryRequest, aqi_data: AQIReading
    ) -> AdvisoryResponse:
        """
        Generate advisory using Gemini AI if API key is present.
        Automatically and seamlessly falls back to the deterministic rule engine on any error.
        """
        client = self._get_client()

        # If no API key configured, fall back immediately to rule-based engine
        if not client:
            return generate_rule_advisory(request, aqi_data)

        user_prompt = build_advisory_prompt(request, aqi_data)

        try:
            # Execute Gemini async request with a 12-second timeout
            config = types.GenerateContentConfig(
                system_instruction=SYSTEM_INSTRUCTION,
                temperature=0.25,
                response_mime_type="application/json",
            )

            # Call async generation
            response = await asyncio.wait_for(
                client.aio.models.generate_content(
                    model=self.model_name,
                    contents=user_prompt,
                    config=config,
                ),
                timeout=12.0,
            )

            response_text = response.text or ""
            cleaned_text = _clean_json_text(response_text)
            parsed_data = json.loads(cleaned_text)

            # Validate structured sections
            daily_routine_raw = parsed_data.get("daily_routine", {})
            indoor_hacks_raw = parsed_data.get("indoor_hacks", [])
            sustainable_swaps_raw = parsed_data.get("sustainable_swaps", [])

            # Construct windows
            windows = []
            for w in daily_routine_raw.get("windows", []):
                windows.append(
                    TimeWindowRecommendation(
                        time_slot=w.get("time_slot", "Daytime"),
                        action=w.get("action", ""),
                        aqi_forecast=w.get("aqi_forecast", aqi_data.us_aqi),
                        reason=w.get("reason", ""),
                    )
                )

            daily_routine = DailyRoutinePlan(
                summary=daily_routine_raw.get("summary", ""),
                best_time_to_go_out=daily_routine_raw.get(
                    "best_time_to_go_out", "1:00 PM - 3:30 PM"
                ),
                windows=windows,
            )

            indoor_hacks = [
                IndoorAirQualityHack(
                    title=h.get("title", ""),
                    description=h.get("description", ""),
                    impact_explanation=h.get("impact_explanation", ""),
                )
                for h in indoor_hacks_raw
                if h.get("title") and h.get("description")
            ]

            sustainable_swaps = [
                SustainableSwap(
                    title=s.get("title", ""),
                    current_practice=s.get("current_practice", ""),
                    recommended_swap=s.get("recommended_swap", ""),
                    impact_metric=s.get("impact_metric", ""),
                    impact_explanation=s.get("impact_explanation", ""),
                )
                for s in sustainable_swaps_raw
                if s.get("title") and s.get("recommended_swap")
            ]

            # Require minimum content quality; if incomplete, fallback
            if not daily_routine.summary or not indoor_hacks or not sustainable_swaps:
                return generate_rule_advisory(request, aqi_data)

            now_str = datetime.datetime.now(datetime.timezone.utc).isoformat()
            return AdvisoryResponse(
                city=request.city,
                aqi=aqi_data.us_aqi,
                pm2_5=aqi_data.pm2_5,
                category=aqi_data.category.value,
                category_hi=aqi_data.category_hi,
                color_hex=aqi_data.color_hex,
                source="gemini",
                language=request.language,
                daily_routine=daily_routine,
                indoor_hacks=indoor_hacks,
                sustainable_swaps=sustainable_swaps,
                generated_at=now_str,
            )

        except Exception as exc:
            # Gracefully log without printing sensitive env vars, and fallback
            logger.warning("Gemini API call failed (%s). Falling back to rule engine.", str(exc))
            return generate_rule_advisory(request, aqi_data)


# Global singleton instance
gemini_service = GeminiAdvisoryService()
