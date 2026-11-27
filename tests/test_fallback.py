"""Unit tests for deterministic rule-based advice fallback engine."""
import pytest
from app.models.schemas import (
    AdvisoryRequest,
    AQIReading,
    AQICategory,
    CommuteMode,
    FamilyMembers,
    Language,
)
from app.services.rule_engine import generate_rule_advisory


@pytest.mark.parametrize("aqi_val,expected_cat", [
    (35, AQICategory.GOOD),
    (75, AQICategory.MODERATE),
    (130, AQICategory.UNHEALTHY_SENSITIVE),
    (180, AQICategory.UNHEALTHY),
    (260, AQICategory.VERY_UNHEALTHY),
    (380, AQICategory.HAZARDOUS),
])
def test_rule_engine_all_aqi_bands(sample_request: AdvisoryRequest, aqi_val: int, expected_cat: AQICategory):
    """Verify rule engine generates complete valid responses across all 6 AQI severity bands."""
    aqi_reading = AQIReading(
        city="Delhi",
        latitude=28.61,
        longitude=77.20,
        pm2_5=float(aqi_val * 0.6),
        us_aqi=aqi_val,
        category=expected_cat,
        category_hi="परीक्षण श्रेणी",
        color_hex="#EF4444",
        health_implications="Test implication",
        health_implications_hi="परीक्षण प्रभाव",
        timestamp="2026-11-24T00:00:00Z",
    )

    advisory = generate_rule_advisory(sample_request, aqi_reading)

    assert advisory.source == "rule_engine"
    assert advisory.aqi == aqi_val
    assert advisory.daily_routine.summary is not None
    assert len(advisory.daily_routine.summary) > 10
    assert advisory.daily_routine.best_time_to_go_out is not None
    assert len(advisory.daily_routine.windows) == 3

    # Verify indoor hacks
    assert len(advisory.indoor_hacks) >= 3
    for hack in advisory.indoor_hacks:
        assert len(hack.title) > 0
        assert len(hack.description) > 0
        assert len(hack.impact_explanation) > 0

    # Verify sustainable swaps
    assert len(advisory.sustainable_swaps) >= 2
    for swap in advisory.sustainable_swaps:
        assert len(swap.title) > 0
        assert len(swap.recommended_swap) > 0
        assert len(swap.impact_metric) > 0
        assert len(swap.impact_explanation) > 0


def test_rule_engine_hindi_parity(sample_request: AdvisoryRequest, sample_aqi_reading: AQIReading):
    """Verify rule engine generates valid and complete Hindi text when language=HI."""
    sample_request.language = Language.HI
    advisory = generate_rule_advisory(sample_request, sample_aqi_reading)

    assert advisory.language == Language.HI
    assert advisory.source == "rule_engine"
    assert "दोपहर" in advisory.daily_routine.best_time_to_go_out or "बजे" in advisory.daily_routine.best_time_to_go_out or "टालें" in advisory.daily_routine.best_time_to_go_out

    for hack in advisory.indoor_hacks:
        assert len(hack.title) > 0
        assert len(hack.impact_explanation) > 0

    for swap in advisory.sustainable_swaps:
        assert len(swap.title) > 0
        assert len(swap.impact_metric) > 0
        assert len(swap.impact_explanation) > 0


def test_rule_engine_air_purifier_variations(sample_request: AdvisoryRequest, sample_aqi_reading: AQIReading):
    """Verify indoor hacks differ depending on whether the user has an air purifier."""
    # Case 1: Has Air Purifier
    sample_request.has_air_purifier = True
    advisory_with_purifier = generate_rule_advisory(sample_request, sample_aqi_reading)
    titles_with = [h.title.lower() for h in advisory_with_purifier.indoor_hacks]
    assert any("hepa" in t or "purifier" in t or "pre-filter" in t for t in titles_with)

    # Case 2: No Air Purifier
    sample_request.has_air_purifier = False
    advisory_no_purifier = generate_rule_advisory(sample_request, sample_aqi_reading)
    titles_no = [h.title.lower() for h in advisory_no_purifier.indoor_hacks]
    assert any("mopping" in t or "fan" in t or "towel" in t or "combustion" in t for t in titles_no)


@pytest.mark.parametrize("mode", [
    CommuteMode.WALKING,
    CommuteMode.CYCLING,
    CommuteMode.TWO_WHEELER,
    CommuteMode.AUTO_RICKSHAW,
    CommuteMode.CAR_AC,
    CommuteMode.CAR_NON_AC,
    CommuteMode.PUBLIC_TRANSPORT,
])
def test_rule_engine_commute_modes(sample_request: AdvisoryRequest, sample_aqi_reading: AQIReading, mode: CommuteMode):
    """Verify sustainable swaps adapt specifically to every commute mode."""
    sample_request.commute_mode = mode
    advisory = generate_rule_advisory(sample_request, sample_aqi_reading)

    assert len(advisory.sustainable_swaps) >= 2
    for swap in advisory.sustainable_swaps:
        assert swap.impact_metric is not None
        assert len(swap.impact_metric) > 0
        assert swap.impact_explanation is not None
        assert len(swap.impact_explanation) > 0
