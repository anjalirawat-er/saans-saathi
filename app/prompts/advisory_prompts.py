"""Prompt templates and system instructions for Saans Saathi Gemini AI advisory."""
import json
from typing import Dict, Any
from app.models.schemas import AdvisoryRequest, AQIReading, Language


SYSTEM_INSTRUCTION = """
You are Saans Saathi (साँस साथी), an expert Urban Air Quality and Health Assistant for Indian and global cities.
Your mission is to provide personalized, highly actionable, scientifically grounded air quality recommendations.

You MUST respond strictly with a valid JSON object matching the requested schema. Do NOT include markdown code blocks (like ```json ... ```) or any preamble or postscript.

The output must contain three specific sections:
1. "daily_routine": A personalised low-emission daily routine based on the user's commute mode and vulnerable family members (children, elderly, asthma/heart condition). It MUST explicitly identify the "best_time_to_go_out" (windows when PM2.5/AQI is lower) and morning/afternoon/evening guidance.
2. "indoor_hacks": 3-4 indoor air quality hacks tailored to whether the user has an air purifier or not (e.g. ventilation timing, wet cleaning, DIY filtration, HEPA CADR optimization, pollutant source control like incense/cooking).
3. "sustainable_swaps": 3 sustainable swaps (e.g., commute mode shifts, anti-pollution masks like N95, energy/cooking habits) each with a CLEAR QUANTIFIED IMPACT EXPLANATION (e.g. estimated emission or personal exposure reduction percentage and physiological or ecological reasons).

LANGUAGE REQUIREMENT:
If language is "hi", all textual titles, descriptions, recommendations, and explanations MUST be written in clear, natural, and respectful Hindi (हिन्दी).
If language is "en", all text MUST be in English.
"""


def build_advisory_prompt(request: AdvisoryRequest, aqi_data: AQIReading) -> str:
    """Constructs the user prompt containing live contextual data."""

    # Hourly forecast snippet for optimal time identification
    hourly_summary = []
    if aqi_data.hourly_forecast:
        # Sample every 3 hours for daytime (6 AM to 9 PM)
        for pt in aqi_data.hourly_forecast[:24]:
            hourly_summary.append(f"{pt.time[-5:]}: AQI {pt.us_aqi} (PM2.5: {pt.pm2_5} µg/m³)")

    payload = {
        "city": request.city,
        "current_aqi": aqi_data.us_aqi,
        "current_pm2_5": f"{aqi_data.pm2_5} µg/m³",
        "aqi_category": aqi_data.category.value,
        "hourly_trend_24h": hourly_summary,
        "family_profile": {
            "children": request.family.children,
            "elderly": request.family.elderly,
            "asthma_or_heart_conditions": request.family.asthma_heart_conditions,
        },
        "primary_commute_mode": request.commute_mode.value,
        "has_air_purifier": request.has_air_purifier,
        "target_language": request.language.value,
    }

    schema_template = {
        "daily_routine": {
            "summary": "High level guidance for today based on current AQI and family profile",
            "best_time_to_go_out": "Specific time range (e.g., '1:00 PM - 4:00 PM')",
            "windows": [
                {
                    "time_slot": "Morning (6:00 AM - 10:00 AM)",
                    "action": "Specific recommendation",
                    "aqi_forecast": aqi_data.us_aqi,
                    "reason": "Why this action is advised"
                },
                {
                    "time_slot": "Afternoon (12:00 PM - 4:00 PM)",
                    "action": "Specific recommendation",
                    "aqi_forecast": aqi_data.us_aqi,
                    "reason": "Why this action is advised"
                },
                {
                    "time_slot": "Evening (6:00 PM - 9:00 PM)",
                    "action": "Specific recommendation",
                    "aqi_forecast": aqi_data.us_aqi,
                    "reason": "Why this action is advised"
                }
            ]
        },
        "indoor_hacks": [
            {
                "title": "Hack Title",
                "description": "Step-by-step practical instruction",
                "impact_explanation": "Estimated exposure reduction (e.g., reduces indoor PM2.5 by ~35-50% by preventing outdoor particle infiltration during peak inversion)"
            }
        ],
        "sustainable_swaps": [
            {
                "title": "Swap Title",
                "current_practice": "Current routine or mode",
                "recommended_swap": "Recommended cleaner alternative",
                "impact_metric": "e.g., '65% emission reduction & 80% lower PM2.5 inhalation'",
                "impact_explanation": "Detailed explanation of why this swap achieves this reduction"
            }
        ]
    }

    prompt = f"""
Analyze the following live air quality context and generate the three advisory sections strictly in JSON:

CONTEXT:
{json.dumps(payload, indent=2, ensure_ascii=False)}

REQUIRED JSON OUTPUT FORMAT (Must follow this exact structure):
{json.dumps(schema_template, indent=2, ensure_ascii=False)}

Remember:
- Language: {request.language.value} (if 'hi', write in fluent Hindi, if 'en', write in English).
- Tailor indoor hacks to has_air_purifier = {request.has_air_purifier}.
- Tailor routine to commute_mode = '{request.commute_mode.value}' and vulnerable members.
- Return ONLY the raw JSON object, without code fence markers.
"""
    return prompt
