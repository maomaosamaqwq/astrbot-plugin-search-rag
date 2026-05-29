"""
内容汇总器 - 生成每日摘要和分类整理
"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from astrbot.api import logger


class Summarizer:
    """内容汇总器"""

    def __init__(self, db):
        self.db = db

    async def get_today_summary(self, group_id: str = None) -> Optional[str]:
        """获取今日汇总"""
        try:
            existing_summary = await self.db.get_today_summary(group_id)
            if existing_summary:
                return existing_summary

            contents = await self.db.get_today_contents(group_id)
            if not contents:
                return None

            return await self._generate_summary(contents, group_id)
        except Exception as e:
            logger.error(f"获取今日汇总失败: {e}")
            return None

    async def _generate_summary(self, contents: List[Dict], group_id: str = None) -> str:
        """生成汇总"""
        try:
            by_keyword = {}
            for content in contents:
                keyword = content.get("search_keyword", "其他")
                if keyword not in by_keyword:
                    by_keyword[keyword] = []
                by_keyword[keyword].append(content)

            by_engine = {}
            for content in contents:
                engine = content.get("source_engine", "未知")
                if engine not in by_engine:
                    by_engine[engine] = []
                by_engine[engine].append(content)

            lines = [
                "今日搜索汇总",
                "═" * 30,
                f"日期：{datetime.now().strftime('%Y-%m-%d')}",
                f"共搜索到 {len(contents)} 条内容",
                "",
                "按关键词分类：",
                "─" * 20,
            ]

            for keyword, items in by_keyword.items():
                lines.append(f"\n  {keyword} ({len(items)} 条)")
                for i, item in enumerate(items[:5], 1):
                    title = item.get("title", "")
                    if len(title) > 30:
                        title = title[:30] + "..."
                    lines.append(f"    {i}. {title}")
                if len(items) > 5:
                    lines.append(f"    ... 还有 {len(items) - 5} 条")

            lines.append("")
            lines.append("按来源分类：")
            lines.append("─" * 20)
            for engine, items in by_engine.items():
                lines.append(f"  {engine}: {len(items)} 条")

            lines.append("")
            lines.append("热门内容：")
            lines.append("─" * 20)
            sorted_contents = sorted(contents, key=lambda x: x.get("rerank_score", 0), reverse=True)
            for i, item in enumerate(sorted_contents[:5], 1):
                title = item.get("title", "")
                if len(title) > 40:
                    title = title[:40] + "..."
                score = item.get("rerank_score", 0)
                lines.append(f"  {i}. {title} (相关度: {score:.2f})")

            summary_text = "\n".join(lines)

            await self.db.save_daily_summary(
                group_id=group_id or "default",
                summary_text=summary_text,
                content_count=len(contents),
                topics=list(by_keyword.keys()),
            )

            return summary_text
        except Exception as e:
            logger.error(f"生成汇总失败: {e}")
            return None

    async def classify_content(self, content: Dict) -> str:
        """对内容进行分类"""
        title = content.get("title", "").lower()
        snippet = content.get("snippet", "").lower()

        categories = {
            "技术": ["python", "java", "编程", "开发", "代码", "github", "api", "框架"],
            "新闻": ["新闻", "今日", "最新", "发布", "宣布"],
            "学术": ["论文", "研究", "学术", "arxiv", "期刊"],
            "娱乐": ["游戏", "电影", "音乐", "综艺"],
        }

        for category, keywords in categories.items():
            for keyword in keywords:
                if keyword in title or keyword in snippet:
                    return category

        return "其他"
