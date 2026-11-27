"""Unit tests for thread-safe in-memory TTL caching."""
import asyncio
import pytest
from app.services.cache_service import TTLCache


@pytest.mark.asyncio
async def test_cache_set_and_get():
    """Verify that cached values can be stored and retrieved."""
    cache = TTLCache(default_ttl_seconds=5)
    await cache.set("test_key", {"aqi": 120})

    value = await cache.get("test_key")
    assert value is not None
    assert value["aqi"] == 120


@pytest.mark.asyncio
async def test_cache_miss():
    """Verify None is returned on missing keys."""
    cache = TTLCache(default_ttl_seconds=5)
    value = await cache.get("non_existent_key")
    assert value is None


@pytest.mark.asyncio
async def test_cache_ttl_expiration():
    """Verify that entries expire after the TTL duration."""
    cache = TTLCache(default_ttl_seconds=1)  # 1 second TTL
    await cache.set("expiring_key", "sample_data", ttl_seconds=1)

    # Immediately available
    val_before = await cache.get("expiring_key")
    assert val_before == "sample_data"

    # Wait for TTL to pass
    await asyncio.sleep(1.1)

    val_after = await cache.get("expiring_key")
    assert val_after is None


def test_coordinate_key_rounding():
    """Verify that coordinates are rounded to 2 decimal places to cluster nearby requests."""
    key1 = TTLCache.make_coordinate_key("aqi", 28.61391, 77.20902)
    key2 = TTLCache.make_coordinate_key("aqi", 28.61444, 77.20891)
    assert key1 == "aqi:28.61:77.21"
    assert key1 == key2
