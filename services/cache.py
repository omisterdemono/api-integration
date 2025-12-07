import typing
import redis.asyncio as redis
import json
from typing import Optional
from config import settings
import logger_config
from logger_config import logger

class RedisCache:
    def __init__(self):
        self.redis_client: Optional[redis.Redis] = None
    
    async def connect(self):
        self.redis_client = redis.Redis.from_url(
            f"redis://{settings.redis_host}:{settings.redis_port}",
            encoding="utf-8",
            decode_responses=True
        )

        try:
            logger.info("Connected to Redis")
        except Exception as e:
            logger.exception("Redis connection failed: %s", e)
            raise
    
    async def disconnect(self):
        if self.redis_client:
            try:
                await self.redis_client.close()
                logger.info("Disconnected from Redis")
            except Exception as e:
                logger.exception("Error closing Redis connection: %s", e)

    
    async def get(self, key: str) -> typing.Optional[dict]:
        if not self.redis_client:
            return None

        value = await self.redis_client.get(key)
        if value:
            data = json.loads(value)
            if isinstance(data, dict):
                return data
            return None
        return None

    
    async def set(self, key: str, value: dict,  ttl: Optional[int] = None):
        if not self.redis_client:
            return
        
        ttl = ttl or settings.cache_ttl
        await self.redis_client.set(key, json.dumps(value), ex=ttl)
    
    async def delete(self, key: str):
        if not self.redis_client:
            return
        
        await self.redis_client.delete(key)

cache = RedisCache()