"""Unit tests for Pydantic input models and validation rules."""
import pytest
from pydantic import ValidationError
from app.models.schemas import (
    AdvisoryRequest,
    CommuteMode,
    FamilyMembers,
    Language,
)


def test_valid_advisory_request():
    """Verify that a valid AdvisoryRequest is parsed correctly."""
    req = AdvisoryRequest(
        city="Mumbai",
        latitude=19.076,
        longitude=72.877,
        family=FamilyMembers(children=True, elderly=False, asthma_heart_conditions=False),
        commute_mode=CommuteMode.PUBLIC_TRANSPORT,
        has_air_purifier=True,
        language=Language.HI,
    )
    assert req.city == "Mumbai"
    assert req.latitude == 19.076
    assert req.longitude == 72.877
    assert req.family.children is True
    assert req.family.has_any_vulnerable is True
    assert req.language == Language.HI


def test_empty_city_validation():
    """Verify that empty or whitespace city raises ValidationError."""
    with pytest.raises(ValidationError):
        AdvisoryRequest(
            city="   ",
            latitude=28.61,
            longitude=77.20,
        )


def test_latitude_range_validation():
    """Verify latitude boundary enforcement [-90, 90]."""
    # Over 90
    with pytest.raises(ValidationError):
        AdvisoryRequest(
            city="Invalid Lat",
            latitude=95.0,
            longitude=77.20,
        )

    # Under -90
    with pytest.raises(ValidationError):
        AdvisoryRequest(
            city="Invalid Lat",
            latitude=-91.5,
            longitude=77.20,
        )


def test_longitude_range_validation():
    """Verify longitude boundary enforcement [-180, 180]."""
    # Over 180
    with pytest.raises(ValidationError):
        AdvisoryRequest(
            city="Invalid Lon",
            latitude=28.61,
            longitude=185.0,
        )

    # Under -180
    with pytest.raises(ValidationError):
        AdvisoryRequest(
            city="Invalid Lon",
            latitude=28.61,
            longitude=-181.0,
        )


def test_invalid_commute_mode():
    """Verify invalid commute mode triggers ValidationError."""
    with pytest.raises(ValidationError):
        AdvisoryRequest(
            city="Delhi",
            latitude=28.61,
            longitude=77.20,
            commute_mode="helicopter",  # type: ignore
        )


def test_family_vulnerability_property():
    """Verify has_any_vulnerable property logic."""
    none_vulnerable = FamilyMembers()
    assert none_vulnerable.has_any_vulnerable is False

    with_child = FamilyMembers(children=True)
    assert with_child.has_any_vulnerable is True

    with_elderly = FamilyMembers(elderly=True)
    assert with_elderly.has_any_vulnerable is True

    with_asthma = FamilyMembers(asthma_heart_conditions=True)
    assert with_asthma.has_any_vulnerable is True
