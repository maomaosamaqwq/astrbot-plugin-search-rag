"""
重排序器 - 调用 AstrBot LLM Provider 进行重排序
"""

import json
from typing import Any, Dict, List

from astrbot.api import logger


class Reranker:
    """重排序器"""

    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.llm_provider = None

    def set_provider(self, llm_provider):
        """设置 LLM Provider"""
        self.llm_provider = llm_provider

    async def rerank(self, query: str, results: List[Dict]) -> List[Dict]:
        """对搜索结果进行重排序"""
        if not self.config.get("enabled", True) or not self.llm_provider:
            return results

        try:
            results_text = ""
            for i, r in enumerate(results[:10], 1):
                results_text += f"{i}. {r.get('title', '')}: {r.get('snippet', '')[:100]}\n"

            prompt = (
                f"请根据以下查询对搜索结果进行相关性评分（0.0-1.0）。\n\n"
                f"查询：{query}\n\n"
                f"搜索结果：\n{results_text}\n\n"
                f"请以 JSON 数组格式返回每个结果的分数，例如：[0.9, 0.7, 0.5, ...]"
            )

            response = await self.llm_provider.generate(prompt)

            try:
                scores = json.loads(response.strip())
                for i, score in enumerate(scores):
                    if i < len(results):
                        results[i]["rerank_score"] = float(score)
            except (json.JSONDecodeError, ValueError):
                logger.warning("重排序分数解析失败，使用原始顺序")

            results.sort(key=lambda x: x.get("rerank_score", 0), reverse=True)

            threshold = float(self.config.get("threshold", 0.5))
            results = [r for r in results if r.get("rerank_score", 0) >= threshold]

            return results

        except Exception as e:
            logger.error(f"重排序失败: {e}")
            return results
