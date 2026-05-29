"""
缓存管理模块
"""

import time
from collections import OrderedDict
from typing import Any, Optional

from astrbot.api import logger


class CacheManager:
    """缓存管理器（LRU + TTL）"""

    def __init__(self, max_size: int = 1000, ttl: int = 3600):
        self.cache: OrderedDict = OrderedDict()
        self.max_size = max_size
        self.ttl = ttl

    def get(self, key: str) -> Optional[Any]:
        """获取缓存"""
        if key in self.cache:
            item = self.cache[key]
            if time.time() - item["timestamp"] > self.ttl:
                del self.cache[key]
                return None
            self.cache.move_to_end(key)
            return item["value"]
        return None

    def set(self, key: str, value: Any):
        """设置缓存"""
        while len(self.cache) >= self.max_size:
            self.cache.popitem(last=False)
        self.cache[key] = {"value": value, "timestamp": time.time()}

    def delete(self, key: str):
        if key in self.cache:
            del self.cache[key]

    def clear(self):
        self.cache.clear()

    def cleanup(self):
        """清理过期缓存"""
        current_time = time.time()
        expired_keys = [
            key for key, item in self.cache.items()
            if current_time - item["timestamp"] > self.ttl
        ]
        for key in expired_keys:
            del self.cache[key]
        if expired_keys:
            logger.info(f"清理了 {len(expired_keys)} 条过期缓存")
