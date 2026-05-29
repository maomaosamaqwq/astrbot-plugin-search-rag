"""
搜索聚合器 - 多引擎并行搜索和结果聚合
"""

import asyncio
from typing import Any, Dict, List, Optional

from astrbot.api import logger

from .engine_base import SearchEngineBase, SearchResult, get_search_engine


class SearchAggregator:
    """搜索聚合器"""

    def __init__(self, engines: List[str], content_filter=None):
        self.content_filter = content_filter
        self.engines: Dict[str, SearchEngineBase] = {}

        for engine_name in engines:
            engine = get_search_engine(engine_name)
            if engine:
                self.engines[engine_name] = engine
                logger.info(f"已加载搜索引擎: {engine_name}")

    async def search(self, keyword: str, engine_name: str = None, max_results: int = 10) -> List[Dict]:
        """执行搜索"""
        results = []

        if self.content_filter and not self.content_filter.check(keyword):
            logger.warning(f"关键词被过滤: {keyword}")
            return []

        if engine_name:
            if engine_name in self.engines:
                engine = self.engines[engine_name]
                engine_results = await engine.search(keyword, max_results)
                results.extend([self._result_to_dict(r) for r in engine_results])
        else:
            tasks = [self._search_engine(e, keyword, max_results) for e in self.engines.values()]
            engine_results = await asyncio.gather(*tasks, return_exceptions=True)

            for result in engine_results:
                if isinstance(result, Exception):
                    logger.error(f"搜索引擎执行失败: {result}")
                    continue
                if isinstance(result, list):
                    results.extend(result)

        results = self._deduplicate(results)
        results.sort(key=lambda x: x.get("rerank_score", 0), reverse=True)

        return results

    async def _search_engine(self, engine: SearchEngineBase, keyword: str, max_results: int) -> List[Dict]:
        """单个引擎搜索"""
        try:
            engine_results = await engine.search(keyword, max_results)
            return [self._result_to_dict(r) for r in engine_results]
        except Exception as e:
            logger.error(f"{engine.name} 搜索失败: {e}")
            return []

    def _result_to_dict(self, result: SearchResult) -> Dict:
        """将 SearchResult 转换为字典"""
        return {
            "title": result.title,
            "url": result.url,
            "snippet": result.snippet,
            "source_engine": result.source_engine,
            "publish_date": result.publish_date,
            "rerank_score": 0.0,
            "extra": result.extra,
        }

    def _deduplicate(self, results: List[Dict]) -> List[Dict]:
        """结果去重"""
        seen_urls = set()
        unique_results = []
        for result in results:
            url = result.get("url", "")
            if url and url not in seen_urls:
                seen_urls.add(url)
                unique_results.append(result)
        return unique_results

    async def close(self):
        """关闭所有搜索引擎"""
        for engine in self.engines.values():
            await engine.close()
