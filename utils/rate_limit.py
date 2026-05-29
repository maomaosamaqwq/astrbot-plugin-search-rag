"""
频率限制模块
"""

import time
from typing import Dict
from collections import defaultdict
from astrbot.api import logger


class RateLimiter:
    """频率限制器"""

    def __init__(self, max_requests_per_minute: int = 10):
        self.max_requests = max_requests_per_minute
        self.requests: Dict[str, list] = defaultdict(list)

    def check(self, user_id: str) -> bool:
        """
        检查是否超过频率限制

        Args:
            user_id: 用户 ID

        Returns:
            是否允许请求
        """
        current_time = time.time()

        # 清理过期记录
        self._cleanup(user_id, current_time)

        # 检查请求数量
        if len(self.requests[user_id]) >= self.max_requests:
            logger.warning(f"用户 {user_id} 请求过于频繁")
            return False

        # 记录请求
        self.requests[user_id].append(current_time)
        return True

    def _cleanup(self, user_id: str, current_time: float):
        """清理过期记录"""
        # 保留最近 1 分钟的记录
        cutoff = current_time - 60
        self.requests[user_id] = [
            t for t in self.requests[user_id]
            if t > cutoff
        ]

    def get_remaining(self, user_id: str) -> int:
        """获取剩余请求次数"""
        current_time = time.time()
        self._cleanup(user_id, current_time)
        return max(0, self.max_requests - len(self.requests[user_id]))

    def reset(self, user_id: str):
        """重置用户请求记录"""
        self.requests[user_id] = []

    def reset_all(self):
        """重置所有请求记录"""
        self.requests.clear()
