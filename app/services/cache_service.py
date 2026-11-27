"""Thread-safe in-memory cache with Time-To-Live (TTL) expiration."""
import asyncio
import time
from typing import Any, Dict, Optional, Tuple
from app.config import settings


class TTLCache:
    """Simple, thread-safe and asyncio-compatible in-memory TTL cache."""

    def __init__(self, default_ttl_seconds: int = settings.CACHE_TTL_SECONDS):
        self.default_ttl = default_ttl_seconds
        self._cache: Dict[str, Tuple[Any, float]] = {}
        self._lock = asyncio.Lock()

    @staticmethod
    def make_coordinate_key(prefix: str, lat: float, lon: float) -> str:
        """Create a cache key rounded to 2 decimal places (~1.1 km resolution)."""
        rounded_lat = round(lat, 2)
        rounded_lon = round(lon, 2)
        return f"{prefix}:{rounded_lat}:{rounded_lon}"

    async def get(self, key: str) -> Optional[Any]:
        """Retrieve a value if present and not expired."""
        async with self._lock:
            if key not in self._cache:
                return None
            value, expires_at = self._cache[key]
            if time.time() > expires_at:
                del self._cache[key]
                return None
            return value

    async def set(self, key: str, value: Any, ttl_seconds: Optional[int] = None) -> None:
        """Store a value with an expiration timestamp."""
        ttl = ttl_seconds if ttl_seconds is not None else self.default_ttl
        expires_at = time.time() + ttl
        async with self._lock:
            self._cache[key] = (value, expires_at)

    async def delete(self, key: str) -> None:
        """Delete an entry from cache."""
        async with self._lock:
            if key in self._cache:
                del self._cache[key]

    async def clear(self) -> None:
        """Clear all entries."""
        async with self._lock:
            self._cache.clear()

    async def size(self) -> int:
        """Return number of valid (unexpired) entries."""
        now = time.time()
        async with self._lock:
            # clean expired entries lazily
            expired_keys = [k for k, (_, exp) in self._cache.items() if now > exp]
            for k in expired_keys:
                del self._cache[k]
            return len(self._cache)


# Global singleton instance for AQI cache
aqi_cache = TTLCache(default_ttl_seconds=settings.CACHE_TTL_SECONDS)
