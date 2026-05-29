"""
RAG 检索 API 接口
"""

from typing import Dict, List, Optional, Any
from astrbot.api import logger


class RAGAPI:
    """RAG 检索 API 接口"""

    def __init__(self, rag_retriever, db, cache):
        self.rag_retriever = rag_retriever
        self.db = db
        self.cache = cache

    async def retrieve(self, query: str, top_k: int = 5, user_id: str = None) -> Dict:
        """
        执行 RAG 检索

        Args:
            query: 查询文本
            top_k: 返回结果数量
            user_id: 用户 ID

        Returns:
            检索结果
        """
        try:
            # 检查缓存
            cache_key = f"rag:{query}:{top_k}"
            cached_result = self.cache.get(cache_key)
            if cached_result:
                return cached_result

            # 执行检索
            results = await self.rag_retriever.retrieve(query, top_k)

            # 记录检索日志
            if user_id and results:
                await self.db.record_rag_query(user_id, query, results)

            # 构建响应
            response = {
                "success": True,
                "query": query,
                "total": len(results),
                "results": results
            }

            # 缓存结果
            self.cache.set(cache_key, response)

            return response

        except Exception as e:
            logger.error(f"RAG 检索 API 调用失败: {e}")
            return {
                "success": False,
                "error": str(e),
                "query": query,
                "results": []
            }

    async def retrieve_with_context(self, query: str, top_k: int = 5, user_id: str = None) -> Dict:
        """
        执行 RAG 检索并返回上下文

        Args:
            query: 查询文本
            top_k: 返回结果数量
            user_id: 用户 ID

        Returns:
            包含检索结果和上下文的字典
        """
        try:
            # 执行检索
            result = await self.rag_retriever.retrieve_with_context(query, top_k)

            # 记录检索日志
            if user_id and result.get("results"):
                await self.db.record_rag_query(user_id, query, result["results"])

            return {
                "success": True,
                "query": query,
                "total": result.get("total", 0),
                "results": result.get("results", []),
                "context": result.get("context", "")
            }

        except Exception as e:
            logger.error(f"RAG 检索并返回上下文失败: {e}")
            return {
                "success": False,
                "error": str(e),
                "query": query,
                "results": [],
                "context": ""
            }

    async def find_similar(self, content_id: int, top_k: int = 5) -> Dict:
        """
        查找相似内容

        Args:
            content_id: 内容 ID
            top_k: 返回结果数量

        Returns:
            相似内容列表
        """
        try:
            results = await self.rag_retriever.find_similar(content_id, top_k)

            return {
                "success": True,
                "content_id": content_id,
                "total": len(results),
                "results": results
            }

        except Exception as e:
            logger.error(f"查找相似内容失败: {e}")
            return {
                "success": False,
                "error": str(e),
                "content_id": content_id,
                "results": []
            }
