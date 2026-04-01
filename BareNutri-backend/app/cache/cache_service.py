import json
from typing import Any, Optional
from app.cache.redis_client import get_redis
from app.utils.logger import logger


class CacheService:
    async def get(self, key: str) -> Optional[Any]:
        try:
            redis = await get_redis()
            if not redis:
                return None
            value = await redis.get(key)
            if value:
                try:
                    return json.loads(value)
                except (json.JSONDecodeError, TypeError):
                    return value
        except Exception as e:
            logger.error(f"Cache GET error for {key}: {e}")
        return None

    async def set(self, key: str, value: Any, ttl: int = 300) -> bool:
        try:
            redis = await get_redis()
            if not redis:
                return False
            if isinstance(value, (dict, list)):
                serialized = json.dumps(value)
            elif hasattr(value, "__dict__"):
                serialized = json.dumps(str(value))
            else:
                serialized = str(value)
            await redis.setex(key, ttl, serialized)
            return True
        except Exception as e:
            logger.error(f"Cache SET error for {key}: {e}")
        return False

    async def delete(self, key: str) -> bool:
        try:
            redis = await get_redis()
            if not redis:
                return False
            await redis.delete(key)
            return True
        except Exception as e:
            logger.error(f"Cache DELETE error for {key}: {e}")
        return False

    async def exists(self, key: str) -> bool:
        try:
            redis = await get_redis()
            if not redis:
                return False
            return bool(await redis.exists(key))
        except Exception as e:
            logger.error(f"Cache EXISTS error for {key}: {e}")
        return False
