import dataclasses
import hashlib
import json

from app.clients.redis_client_manager import redis_client_manager
from app.core.log import logger


class _CacheEncoder(json.JSONEncoder):
    def default(self, o):
        if dataclasses.is_dataclass(o):
            return dataclasses.asdict(o)
        return super().default(o)


class CacheService:
    """Caching layer with graceful degradation when Redis is unavailable."""

    METADATA_TTL = 3600       # 1 hour for table/column/metric info
    EMBEDDING_TTL = 86400     # 24 hours for embedding vectors
    QUERY_RESULT_TTL = 300    # 5 minutes for query results

    async def _redis(self):
        return redis_client_manager.client

    @property
    def available(self) -> bool:
        return redis_client_manager.is_available

    def _make_key(self, prefix: str, *parts: str) -> str:
        combined = ":".join(parts)
        digest = hashlib.sha256(combined.encode()).hexdigest()[:16]
        return f"{prefix}:{digest}"

    async def get_or_set(self, key: str, ttl: int, factory, decoder=None):
        """Get from cache, or call factory and cache the result.

        decoder: optional callable to convert cached JSON data back to objects.
        """
        if not self.available:
            return await factory()

        try:
            cached = await (await self._redis()).get(key)
            if cached:
                logger.debug(f"Cache HIT: {key}")
                data = json.loads(cached)
                return decoder(data) if decoder else data
        except Exception as e:
            logger.warning(f"Cache read failed: {e}")

        value = await factory()
        try:
            serialized = json.dumps(value, cls=_CacheEncoder, ensure_ascii=False)
            await (await self._redis()).setex(key, ttl, serialized)
            logger.debug(f"Cache SET: {key}")
        except Exception as e:
            logger.warning(f"Cache write failed: {e}")
        return value

    async def invalidate_pattern(self, pattern: str):
        if not self.available:
            return
        try:
            r = await self._redis()
            keys = await r.keys(pattern)
            if keys:
                await r.delete(*keys)
            logger.info(f"Cache invalidated: {pattern} ({len(keys)} keys)")
        except Exception as e:
            logger.warning(f"Cache invalidation failed: {e}")
