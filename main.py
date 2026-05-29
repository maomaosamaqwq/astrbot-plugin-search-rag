"""
AstrBot 智能搜索 RAG 插件 - 主要逻辑

与 AstrBot 知识库系统兼容的实现
"""

import asyncio
import os
from collections.abc import AsyncGenerator
from typing import Any

from astrbot.api import AstrBotConfig, logger
from astrbot.api.event import AstrMessageEvent, filter
from astrbot.api.star import Context, Star, StarTools, register

from astrbot.core.db.vec_db.faiss_impl.vec_db import FaissVecDB

from .config import (
    get_available_engines,
    get_blocked_keywords,
    get_config,
    get_search_keywords,
    get_section,
)
from .database.models import DatabaseManager
from .rag.retriever import RAGRetriever
from .rerank.reranker import Reranker
from .scheduler.task_manager import TaskManager
from .search.aggregator import SearchAggregator
from .summary.summarizer import Summarizer
from .utils.cache import CacheManager
from .utils.content_filter import ContentFilter
from .utils.rate_limit import RateLimiter


@register(
    name="astrbot_plugin_search_rag",
    desc="定时搜索、内容汇总、RAG 检索插件（兼容 AstrBot 知识库）",
    author="Your Name",
    version="1.0.0",
)
class SearchRAGPlugin(Star):
    """AstrBot 智能搜索 RAG 插件"""

    def __init__(self, context: Context, config: AstrBotConfig):
        super().__init__(context)
        self.context = context
        self.config = config

        self.data_dir = str(StarTools.get_data_dir())

        # 解析配置
        safety_cfg = get_section(self.config, "safety")
        display_cfg = get_section(self.config, "display")
        engines_cfg = get_section(self.config, "search_engines")
        scheduler_cfg = get_section(self.config, "scheduler")
        rerank_cfg = get_section(self.config, "rerank")
        rag_cfg = get_section(self.config, "rag")

        # 初始化模块
        self.db = DatabaseManager(os.path.join(self.data_dir, "search.db"))
        self.cache = CacheManager(max_size=1000, ttl=3600)
        self.rate_limiter = RateLimiter(
            max_requests_per_minute=int(safety_cfg.get("rate_limit", 10))
        )
        self.content_filter = ContentFilter(
            filter_enabled=bool(safety_cfg.get("filter_enabled", True)),
            blocked_keywords=get_blocked_keywords(self.config),
        )

        self.search_aggregator = SearchAggregator(
            engines=get_available_engines(self.config),
            content_filter=self.content_filter,
        )

        self.reranker = Reranker(config=rerank_cfg)

        self.rag_retriever = RAGRetriever(
            config=rag_cfg,
            reranker=self.reranker,
        )

        self.task_manager = TaskManager(
            config=scheduler_cfg,
            search_aggregator=self.search_aggregator,
            db=self.db,
        )

        self.summarizer = Summarizer(db=self.db)

        # AstrBot 组件
        self.llm_provider = None
        self.embedding_provider = None
        self.vec_db = None

        self._initialized = False
        asyncio.create_task(self._initialize_plugin())

        logger.info("AstrBot 智能搜索 RAG 插件已加载")

    async def _initialize_plugin(self):
        """插件初始化"""
        try:
            await self._initialize_providers()
            await self._initialize_vec_db()
            await self.db.initialize()
            await self.task_manager.start()
            await self._auto_create_tasks()
            self._initialized = True
            logger.info("插件初始化完成")
        except Exception as e:
            logger.error(f"插件初始化失败: {e}")

    async def _auto_create_tasks(self):
        """根据配置自动创建定时搜索任务"""
        try:
            scheduler_cfg = get_section(self.config, "scheduler")
            if not scheduler_cfg.get("enabled", True):
                return

            keywords = get_search_keywords(self.config)
            if not keywords:
                return

            search_times = scheduler_cfg.get("search_times", "08:00,12:00,18:00")
            times = [t.strip() for t in search_times.split(",") if t.strip()]

            if not times:
                return

            # 检查是否已有相同配置的任务
            existing_tasks = await self.db.get_scheduled_tasks()
            existing_keywords_sets = set()
            for task in existing_tasks:
                key = tuple(sorted(task.get("keywords", [])))
                existing_keywords_sets.add(key)

            new_keywords = tuple(sorted(keywords))
            if new_keywords in existing_keywords_sets:
                logger.info("配置的关键词任务已存在，跳过自动创建")
                return

            # 为每个时间点创建定时任务
            for time_str in times:
                parts = time_str.split(":")
                if len(parts) == 2:
                    hour, minute = parts[0], parts[1]
                    cron_expr = f"{minute} {hour} * * *"

                    task_name = f"自动搜索-{time_str}"
                    await self.task_manager.add_task(
                        user_id="system",
                        group_id="auto",
                        task_name=task_name,
                        keywords=keywords,
                        schedule_time=cron_expr,
                    )
                    logger.info(f"已创建定时任务: {task_name}, 关键词: {keywords}")

        except Exception as e:
            logger.error(f"自动创建定时任务失败: {e}")

    async def _initialize_providers(self):
        """初始化 AstrBot Provider"""
        try:
            rerank_cfg = get_section(self.config, "rerank")
            provider_id = rerank_cfg.get("provider_id", "")

            if provider_id:
                self.llm_provider = self.context.get_provider_by_id(provider_id)
            if not self.llm_provider:
                self.llm_provider = self.context.get_using_provider()

            if self.llm_provider:
                self.reranker.set_provider(self.llm_provider)
                logger.info("已加载 LLM Provider（用于重排序）")
            else:
                logger.warning("未找到 LLM Provider，重排序功能将不可用")

            embedding_providers = self.context.get_all_embedding_providers()
            if embedding_providers:
                self.embedding_provider = embedding_providers[0]
                self.rag_retriever.set_embedding_provider(self.embedding_provider)
                logger.info("已加载 Embedding Provider")
            else:
                logger.warning("未找到 Embedding Provider，向量检索功能将不可用")
        except Exception as e:
            logger.error(f"初始化 Provider 失败: {e}")

    async def _initialize_vec_db(self):
        """初始化向量数据库（兼容 AstrBot 知识库）"""
        try:
            if not self.embedding_provider:
                logger.warning("Embedding Provider 未就绪，跳过向量数据库初始化")
                return

            db_path = os.path.join(self.data_dir, "search_rag.db")
            index_path = os.path.join(self.data_dir, "search_rag.index")

            self.vec_db = FaissVecDB(db_path, index_path, self.embedding_provider)
            await self.vec_db.initialize()

            self.rag_retriever.set_vec_db(self.vec_db)
            self.rag_retriever.set_db(self.db)

            logger.info(f"向量数据库已初始化: {self.data_dir}")
        except Exception as e:
            logger.error(f"初始化向量数据库失败: {e}")
            self.vec_db = None

    async def terminate(self):
        """插件卸载"""
        try:
            await self.task_manager.stop()
            await self.search_aggregator.close()
            await self.db.close()
            logger.info("插件已卸载")
        except Exception as e:
            logger.error(f"插件卸载失败: {e}")

    # ==================== LLM 工具注册 ====================

    @filter.llm_tool()
    async def search_rag_tool(self, event: AstrMessageEvent, query: str):
        """搜索知识库中的内容，用于回答用户关于已搜索过的信息的问题。

        Args:
            query(string): 要检索的查询内容
        """
        try:
            if not self.vec_db:
                return "知识库未初始化，无法检索。"

            results = await self.rag_retriever.retrieve(query, top_k=5)
            if not results:
                return "未找到相关内容。"

            parts = []
            for i, r in enumerate(results, 1):
                title = r.get("title", "")
                snippet = r.get("snippet", "")
                parts.append(f"{i}. {title}: {snippet[:200]}")

            return "\n".join(parts)
        except Exception as e:
            logger.error(f"RAG 工具调用失败: {e}")
            return f"检索失败: {e}"

    # ==================== 命令组 ====================

    @filter.command_group("search")
    def search_group(self):
        """搜索命令组 /search"""
        pass

    @search_group.command("query", priority=10)
    async def search_query(
        self, event: AstrMessageEvent, keyword: str, engine: str = None
    ) -> AsyncGenerator[Any, None]:
        """搜索命令。用法: /search query <关键词> [引擎]"""
        user_id = str(event.get_sender_id())
        group_id = str(event.get_group_id())

        if not self.rate_limiter.check(user_id):
            yield event.plain_result("搜索过于频繁，请稍后再试")
            return

        yield event.plain_result(f"正在搜索: {keyword}...")

        try:
            results = await self.search_aggregator.search(keyword, engine)

            if not results:
                yield event.plain_result("未找到相关结果")
                return

            rerank_cfg = get_section(self.config, "rerank")
            if rerank_cfg.get("enabled") and self.llm_provider:
                results = await self.reranker.rerank(keyword, results)

            await self.db.store_contents(results, keyword)

            if self.vec_db and self.embedding_provider:
                await self._index_to_vec_db(results, keyword)

            await self.db.record_search(user_id, group_id, keyword, "instant", len(results))

            display_cfg = get_section(self.config, "display")
            max_results = int(display_cfg.get("max_results", 5))
            response = self._format_search_results(results[:max_results], display_cfg)
            yield event.plain_result(response)

        except Exception as e:
            logger.error(f"搜索失败: {e}")
            yield event.plain_result(f"搜索失败: {str(e)}")

    async def _index_to_vec_db(self, results, keyword):
        """将搜索结果索引到 AstrBot 知识库"""
        try:
            if not self.vec_db:
                return
            for result in results:
                text = f"{result['title']}\n{result.get('snippet', '')}"
                metadata = {
                    "source": "search",
                    "keyword": keyword,
                    "url": result.get("url", ""),
                    "engine": result.get("source_engine", ""),
                }
                await self.vec_db.add(text, metadata=metadata)
            logger.info(f"已将 {len(results)} 条结果索引到知识库")
        except Exception as e:
            logger.error(f"索引到知识库失败: {e}")

    @search_group.command("rag", priority=10)
    async def search_rag(
        self, event: AstrMessageEvent, query: str
    ) -> AsyncGenerator[Any, None]:
        """RAG 语义检索命令。用法: /search rag <查询>"""
        user_id = str(event.get_sender_id())

        if not self.rate_limiter.check(f"rag_{user_id}"):
            yield event.plain_result("检索过于频繁，请稍后再试")
            return

        yield event.plain_result(f"正在语义检索: {query}...")

        try:
            if not self.vec_db:
                yield event.plain_result("向量数据库未初始化，请检查 Embedding Provider 配置")
                return

            rag_cfg = get_section(self.config, "rag")
            top_k = int(rag_cfg.get("top_k", 5))
            results = await self.rag_retriever.retrieve(query, top_k)

            if not results:
                yield event.plain_result("未找到相关内容")
                return

            await self.db.record_rag_query(user_id, query, results)

            response = self._format_rag_results(results)
            yield event.plain_result(response)

        except Exception as e:
            logger.error(f"RAG 检索失败: {e}")
            yield event.plain_result(f"检索失败: {str(e)}")

    @search_group.command("today", priority=10)
    async def search_today(
        self, event: AstrMessageEvent
    ) -> AsyncGenerator[Any, None]:
        """查看今日搜索汇总。"""
        group_id = str(event.get_group_id())
        summary = await self.summarizer.get_today_summary(group_id)

        if not summary:
            yield event.plain_result("今日暂无搜索内容")
            return

        yield event.plain_result(summary)

    @search_group.command("history", priority=10)
    async def search_history(
        self, event: AstrMessageEvent
    ) -> AsyncGenerator[Any, None]:
        """查看搜索历史。"""
        user_id = str(event.get_sender_id())
        history = await self.db.get_search_history(user_id, limit=10)

        if not history:
            yield event.plain_result("暂无搜索历史")
            return

        response = "搜索历史记录\n" + "─" * 20 + "\n"
        for item in history:
            response += f"  {item['query']} ({item['timestamp']})\n"
        response += "─" * 20 + "\n清除历史: /search clear"

        yield event.plain_result(response)

    @search_group.command("favorite", priority=10)
    async def search_favorite(
        self, event: AstrMessageEvent, action: str = "list", content_id: int = None
    ) -> AsyncGenerator[Any, None]:
        """收藏管理。用法: /search favorite [list|add <内容ID>]"""
        user_id = str(event.get_sender_id())

        if action == "list":
            favorites = await self.db.get_favorites(user_id)
            if not favorites:
                yield event.plain_result("暂无收藏内容")
                return

            response = "收藏内容\n" + "─" * 20 + "\n"
            for fav in favorites:
                response += f"  {fav['title']}\n  {fav['url']}\n\n"
            yield event.plain_result(response)

        elif action == "add" and content_id is not None:
            try:
                await self.db.add_favorite(user_id, content_id)
                yield event.plain_result("已添加到收藏")
            except ValueError:
                yield event.plain_result("无效的内容 ID")
        else:
            yield event.plain_result("用法: /search favorite 或 /search favorite add <内容ID>")

    @search_group.command("stats", priority=10)
    async def search_stats(
        self, event: AstrMessageEvent
    ) -> AsyncGenerator[Any, None]:
        """查看搜索统计。"""
        user_id = str(event.get_sender_id())
        group_id = str(event.get_group_id())
        stats = await self.db.get_stats(user_id, group_id)

        response = "搜索统计\n" + "─" * 20 + "\n"
        response += f"  总搜索次数: {stats['total_searches']}\n"
        response += f"  总内容数: {stats['total_contents']}\n"
        response += f"  收藏数: {stats['total_favorites']}\n"
        response += f"  RAG 检索次数: {stats['total_rag_queries']}\n"
        response += "─" * 20 + "\n"
        response += f"  今日搜索: {stats['today_searches']} 次\n"
        response += f"  知识库状态: {'已连接' if self.vec_db else '未连接'}"

        yield event.plain_result(response)

    @search_group.command("clear", priority=10)
    async def search_clear(
        self, event: AstrMessageEvent
    ) -> AsyncGenerator[Any, None]:
        """清除个人搜索历史。"""
        user_id = str(event.get_sender_id())
        await self.db.clear_search_history(user_id)
        yield event.plain_result("已清除搜索历史")

    @search_group.command("help", priority=10)
    async def search_help(
        self, event: AstrMessageEvent
    ) -> AsyncGenerator[Any, None]:
        """显示帮助信息。"""
        help_text = """搜索插件帮助
──────────────────
搜索命令：
  /search query <关键词> [引擎] - 搜索内容
  /search rag <查询> - 语义检索
  /search today - 查看今日汇总
  /search history - 查看搜索历史
  /search favorite - 查看收藏
  /search stats - 查看统计
  /search clear - 清除历史
  /search help - 显示帮助
──────────────────
支持的搜索引擎：
  baidu, google, bing, github, stackoverflow, arxiv"""
        yield event.plain_result(help_text)

    # ==================== 格式化方法 ====================

    def _format_search_results(self, results, display_cfg):
        """格式化搜索结果"""
        fmt = display_cfg.get("format", "card")
        if fmt == "card":
            return self._format_card_results(results, display_cfg)
        return self._format_text_results(results)

    def _format_card_results(self, results, display_cfg):
        """卡片格式"""
        response = "搜索结果\n" + "─" * 20 + "\n"
        for i, result in enumerate(results, 1):
            response += f"{i}. {result['title']}\n"
            if display_cfg.get("show_snippet", True) and result.get("snippet"):
                snippet = result["snippet"]
                if len(snippet) > 100:
                    snippet = snippet[:100] + "..."
                response += f"   {snippet}\n"
            if display_cfg.get("show_url", True):
                response += f"   {result['url']}\n"
            if display_cfg.get("show_score", True) and result.get("rerank_score"):
                response += f"   相关度: {result['rerank_score']:.2f}\n"
            response += f"   来源: {result.get('source_engine', '未知')}\n\n"

        response += "─" * 20 + "\n"
        response += f"共找到 {len(results)} 条结果"
        return response

    def _format_text_results(self, results):
        """文本格式"""
        lines = []
        for i, result in enumerate(results, 1):
            lines.append(f"{i}. {result['title']}\n   {result['url']}")
        return "\n".join(lines)

    def _format_rag_results(self, results):
        """格式化 RAG 检索结果"""
        response = "语义检索结果\n" + "─" * 20 + "\n"
        for i, result in enumerate(results, 1):
            if hasattr(result, "text"):
                response += f"{i}. {result.text[:200]}\n"
                if hasattr(result, "score"):
                    response += f"   相关度: {result.score:.2f}\n"
            elif isinstance(result, dict):
                response += f"{i}. {result.get('title', '无标题')}\n"
                if result.get("snippet"):
                    snippet = result["snippet"]
                    if len(snippet) > 150:
                        snippet = snippet[:150] + "..."
                    response += f"   {snippet}\n"
                if result.get("url"):
                    response += f"   {result['url']}\n"
                if result.get("score"):
                    response += f"   相关度: {result['score']:.2f}\n"
            response += "\n"

        response += "─" * 20 + "\n"
        response += f"共找到 {len(results)} 条相关内容"
        return response
