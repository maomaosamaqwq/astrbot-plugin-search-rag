"""
搜索 API 接口
"""

from typing import Dict, List, Optional, Any
from astrbot.api import logger


class SearchAPI:
    """搜索 API 接口"""

    def __init__(self, search_aggregator, reranker, db, cache):
        self.search_aggregator = search_aggregator
        self.reranker = reranker
        self.db = db
        self.cache = cache

    async def search(self, keyword: str, engine: str = None, max_results: int = 10) -> Dict:
        """
        执行搜索

        Args:
            keyword: 搜索关键词
            engine: 指定搜索引擎
            max_results: 最大结果数

        Returns:
            搜索结果
        """
        try:
            # 检查缓存
            cache_key = f"search:{keyword}:{engine}:{max_results}"
            cached_result = self.cache.get(cache_key)
            if cached_result:
                return cached_result

            # 执行搜索
            results = await self.search_aggregator.search(keyword, engine, max_results)

            # 重排序
            if results:
                results = await self.reranker.rerank(keyword, results)

            # 存储到数据库
            if results:
                await self.db.store_contents(results, keyword)

            # 构建响应
            response = {
                "success": True,
                "keyword": keyword,
                "engine": engine,
                "total": len(results),
                "results": results
            }

            # 缓存结果
            self.cache.set(cache_key, response)

            return response

        except Exception as e:
            logger.error(f"搜索 API 调用失败: {e}")
            return {
                "success": False,
                "error": str(e),
                "keyword": keyword,
                "results": []
            }

    async def get_content(self, content_id: int) -> Dict:
        """获取内容详情"""
        try:
            content = await self.db.get_content_by_id(content_id)

            if not content:
                return {
                    "success": False,
                    "error": "内容不存在"
                }

            return {
                "success": True,
                "content": content
            }

        except Exception as e:
            logger.error(f"获取内容失败: {e}")
            return {
                "success": False,
                "error": str(e)
            }

    async def get_search_history(self, user_id: str, limit: int = 10) -> Dict:
        """获取搜索历史"""
        try:
            history = await self.db.get_search_history(user_id, limit)

            return {
                "success": True,
                "history": history
            }

        except Exception as e:
            logger.error(f"获取搜索历史失败: {e}")
            return {
                "success": False,
                "error": str(e)
            }

    async def get_stats(self, user_id: str, group_id: str) -> Dict:
        """获取统计数据"""
        try:
            stats = await self.db.get_stats(user_id, group_id)

            return {
                "success": True,
                "stats": stats
            }

        except Exception as e:
            logger.error(f"获取统计数据失败: {e}")
            return {
                "success": False,
                "error": str(e)
            }
