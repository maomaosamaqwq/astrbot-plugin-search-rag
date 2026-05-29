"""
RAG 检索器 - 语义检索和上下文构建
"""

from typing import Any, Dict, List, Optional

from astrbot.api import logger


class RAGRetriever:
    """RAG 检索器"""

    def __init__(self, config: Dict[str, Any], reranker=None):
        self.config = config
        self.vec_db = None
        self.embedding_provider = None
        self.db = None
        self.reranker = reranker

    def set_vec_db(self, vec_db):
        self.vec_db = vec_db

    def set_embedding_provider(self, provider):
        self.embedding_provider = provider

    def set_db(self, db):
        self.db = db

    async def retrieve(self, query: str, top_k: int = None) -> List[Dict]:
        """执行语义检索"""
        if not self.config.get("enabled", True):
            logger.warning("RAG 检索功能已禁用")
            return []

        if not self.vec_db:
            logger.warning("向量数据库未初始化")
            return []

        try:
            if top_k is None:
                top_k = int(self.config.get("top_k", 5))

            results = await self.vec_db.search(query, top_k=top_k)
            if not results:
                return []

            formatted_results = []
            for result in results:
                if hasattr(result, "text"):
                    item = {
                        "title": result.text.split("\n")[0] if "\n" in result.text else result.text[:100],
                        "snippet": result.text,
                        "url": "",
                        "score": getattr(result, "score", 0.0),
                    }
                    if hasattr(result, "metadata") and result.metadata:
                        item["url"] = result.metadata.get("url", "")
                        item["source_engine"] = result.metadata.get("engine", "")
                    formatted_results.append(item)
                elif isinstance(result, dict):
                    formatted_results.append(result)

            threshold = float(self.config.get("similarity_threshold", 0.6))
            formatted_results = [r for r in formatted_results if r.get("score", 0) >= threshold]

            if self.reranker and self.config.get("rerank_top_k"):
                formatted_results = await self.reranker.rerank(query, formatted_results)
                formatted_results = formatted_results[:int(self.config["rerank_top_k"])]

            return formatted_results[:top_k]

        except Exception as e:
            logger.error(f"RAG 检索失败: {e}")
            return []

    async def retrieve_with_context(self, query: str, top_k: int = None) -> Dict:
        """执行检索并构建上下文"""
        try:
            results = await self.retrieve(query, top_k)
            if not results:
                return {"results": [], "context": "", "total": 0}

            context = self._build_context(results)
            return {"results": results, "context": context, "total": len(results)}
        except Exception as e:
            logger.error(f"检索并构建上下文失败: {e}")
            return {"results": [], "context": "", "total": 0}

    def _build_context(self, results: List[Dict]) -> str:
        """构建上下文"""
        try:
            context_parts = []
            current_length = 0
            max_length = 4000

            for result in results:
                title = result.get("title", "")
                snippet = result.get("snippet", "")
                url = result.get("url", "")
                content = f"标题：{title}\n摘要：{snippet}\n链接：{url}\n"

                if current_length + len(content) > max_length:
                    break

                context_parts.append(content)
                current_length += len(content)

            return "\n---\n".join(context_parts)
        except Exception as e:
            logger.error(f"构建上下文失败: {e}")
            return ""

    async def find_similar(self, content_id: int, top_k: int = 5) -> List[Dict]:
        """查找相似内容"""
        if not self.vec_db or not self.db:
            return []

        try:
            content = await self.db.get_content_by_id(content_id)
            if not content:
                return []

            query = f"{content.get('title', '')} {content.get('snippet', '')}"
            results = await self.retrieve(query, top_k + 1)
            results = [r for r in results if r.get("id") != content_id]
            return results[:top_k]
        except Exception as e:
            logger.error(f"查找相似内容失败: {e}")
            return []
