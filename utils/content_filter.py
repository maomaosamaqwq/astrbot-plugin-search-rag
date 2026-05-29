"""
内容过滤模块
"""

from typing import List

from astrbot.api import logger


class ContentFilter:
    """内容过滤器"""

    def __init__(self, filter_enabled: bool = True, blocked_keywords: List[str] = None):
        self.filter_enabled = filter_enabled
        self.blocked_keywords = [kw.lower() for kw in (blocked_keywords or [])]

    def check(self, text: str) -> bool:
        """检查文本是否通过过滤。True=通过，False=被过滤。"""
        if not self.filter_enabled or not text:
            return True

        text_lower = text.lower()
        for keyword in self.blocked_keywords:
            if keyword in text_lower:
                logger.warning(f"内容被过滤，包含敏感词: {keyword}")
                return False
        return True

    def filter_results(self, results: list) -> list:
        """过滤搜索结果"""
        if not self.filter_enabled:
            return results

        filtered = []
        for result in results:
            title = result.get("title", "")
            snippet = result.get("snippet", "")
            if self.check(title) and self.check(snippet):
                filtered.append(result)
        return filtered

    def add_blocked_keyword(self, keyword: str):
        if keyword.lower() not in self.blocked_keywords:
            self.blocked_keywords.append(keyword.lower())

    def remove_blocked_keyword(self, keyword: str):
        if keyword.lower() in self.blocked_keywords:
            self.blocked_keywords.remove(keyword.lower())

    def get_blocked_keywords(self) -> List[str]:
        return self.blocked_keywords.copy()
