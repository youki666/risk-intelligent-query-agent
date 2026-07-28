from redis.asyncio import Redis

from app.conf.app_config import app_config
from app.core.log import logger


class RedisClientManager:
    def __init__(self):
        self.client: Redis | None = None
        self.enabled = app_config.redis.enabled

    def init(self):
        if not self.enabled:
            logger.info("Redis is disabled, skipping initialization")
            return
        try:
            self.client = Redis(
                host=app_config.redis.host,
                port=app_config.redis.port,
                db=app_config.redis.db,
                password=app_config.redis.password or None,
                decode_responses=True,
            )
            logger.info(f"Redis client initialized: {app_config.redis.host}:{app_config.redis.port}")
        except Exception as e:
            logger.warning(f"Redis initialization failed (will degrade gracefully): {e}")
            self.enabled = False

    async def close(self):
        if self.client:
            await self.client.close()
            logger.info("Redis client closed")

    @property
    def is_available(self) -> bool:
        return self.client is not None and self.enabled


redis_client_manager = RedisClientManager()
