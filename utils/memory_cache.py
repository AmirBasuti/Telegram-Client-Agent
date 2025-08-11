"""
In-Memory Cache Manager
مدیر کش حافظه داخلی
"""

import asyncio
import time
from typing import Dict, Any, Optional
from dataclasses import dataclass
from loguru import logger


@dataclass
class CacheItem:
    """Cache item with expiration"""
    value: Any
    expires_at: float


class MemoryCache:
    """Simple in-memory cache to replace Redis functionality"""
    
    def __init__(self):
        self._cache: Dict[str, CacheItem] = {}
        self._cleanup_task = None
        self._running = False
    
    async def start(self):
        """Start the cache cleanup task"""
        if not self._running:
            self._running = True
            self._cleanup_task = asyncio.create_task(self._cleanup_expired())
            logger.info("Memory cache started")
    
    async def stop(self):
        """Stop the cache and cleanup"""
        self._running = False
        if self._cleanup_task:
            self._cleanup_task.cancel()
            try:
                await self._cleanup_task
            except asyncio.CancelledError:
                pass
        self._cache.clear()
        logger.info("Memory cache stopped")
    
    async def set(self, key: str, value: Any, ttl: int = 3600):
        """Set a value in cache with TTL (time to live)"""
        expires_at = time.time() + ttl
        self._cache[key] = CacheItem(value=value, expires_at=expires_at)
        logger.debug(f"Cached key: {key} (TTL: {ttl}s)")
    
    async def get(self, key: str) -> Optional[Any]:
        """Get a value from cache"""
        item = self._cache.get(key)
        if item is None:
            return None
        
        # Check if expired
        if time.time() > item.expires_at:
            del self._cache[key]
            return None
        
        return item.value
    
    async def delete(self, key: str) -> bool:
        """Delete a key from cache"""
        if key in self._cache:
            del self._cache[key]
            logger.debug(f"Deleted cache key: {key}")
            return True
        return False
    
    async def exists(self, key: str) -> bool:
        """Check if key exists and is not expired"""
        value = await self.get(key)
        return value is not None
    
    async def clear(self):
        """Clear all cache"""
        self._cache.clear()
        logger.info("Memory cache cleared")
    
    async def _cleanup_expired(self):
        """Background task to cleanup expired items"""
        while self._running:
            try:
                current_time = time.time()
                expired_keys = [
                    key for key, item in self._cache.items()
                    if current_time > item.expires_at
                ]
                
                for key in expired_keys:
                    del self._cache[key]
                
                if expired_keys:
                    logger.debug(f"Cleaned up {len(expired_keys)} expired cache items")
                
                # Cleanup every 60 seconds
                await asyncio.sleep(60)
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Cache cleanup error: {e}")
                await asyncio.sleep(60)


class UserContextManager:
    """Manages user context using memory cache"""
    
    def __init__(self, cache: MemoryCache):
        self.cache = cache
    
    async def cache_user_context(self, user_id: int, context: dict, ttl: int = 3600):
        """Cache user context"""
        try:
            await self.cache.set(f"user_context:{user_id}", context, ttl)
            logger.debug(f"Cached context for user {user_id}")
        except Exception as e:
            logger.error(f"Failed to cache user context: {e}")
    
    async def get_user_context(self, user_id: int) -> Optional[dict]:
        """Get cached user context"""
        try:
            context = await self.cache.get(f"user_context:{user_id}")
            return context
        except Exception as e:
            logger.error(f"Failed to get user context: {e}")
            return None
    
    async def update_user_context(self, user_id: int, updates: dict, ttl: int = 3600):
        """Update user context with new data"""
        try:
            existing_context = await self.get_user_context(user_id) or {}
            existing_context.update(updates)
            await self.cache_user_context(user_id, existing_context, ttl)
        except Exception as e:
            logger.error(f"Failed to update user context: {e}")
    
    async def clear_user_context(self, user_id: int):
        """Clear user context"""
        try:
            await self.cache.delete(f"user_context:{user_id}")
            logger.debug(f"Cleared context for user {user_id}")
        except Exception as e:
            logger.error(f"Failed to clear user context: {e}")


# Global cache instance
memory_cache = MemoryCache()
user_context_manager = UserContextManager(memory_cache)
