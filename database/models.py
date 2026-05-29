"""
数据库模型和管理器
"""

import hashlib
import json
from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import Column, DateTime, Float, Integer, LargeBinary, String, Text, Boolean, create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

Base = declarative_base()


class SearchContent(Base):
    """搜索内容表"""
    __tablename__ = "search_contents"

    id = Column(Integer, primary_key=True, autoincrement=True)
    content_hash = Column(String(64), unique=True, nullable=False, index=True)
    title = Column(String(500), nullable=False)
    snippet = Column(Text)
    url = Column(String(1000), nullable=False)
    source_engine = Column(String(50), nullable=False)
    search_keyword = Column(String(200), nullable=False)
    publish_date = Column(DateTime)
    crawled_at = Column(DateTime, default=datetime.utcnow)
    rerank_score = Column(Float, default=0.0)
    embedding_vector = Column(LargeBinary)
    category = Column(String(50))
    importance_score = Column(Float, default=0.0)


class ScheduledTask(Base):
    """定时任务表"""
    __tablename__ = "scheduled_tasks"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(String(50), nullable=False)
    group_id = Column(String(50), nullable=False)
    task_name = Column(String(100), nullable=False)
    keywords = Column(Text, nullable=False)
    schedule_time = Column(String(100), nullable=False)
    is_enabled = Column(Boolean, default=True)
    last_run_at = Column(DateTime)
    next_run_at = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow)


class SearchHistory(Base):
    """搜索历史表"""
    __tablename__ = "search_history"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(String(50), nullable=False, index=True)
    group_id = Column(String(50), nullable=False)
    query = Column(String(500), nullable=False)
    search_type = Column(String(20), nullable=False)
    results_count = Column(Integer, default=0)
    timestamp = Column(DateTime, default=datetime.utcnow)


class Favorite(Base):
    """收藏表"""
    __tablename__ = "favorites"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(String(50), nullable=False, index=True)
    content_id = Column(Integer, nullable=False)
    note = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)


class DailySummary(Base):
    """每日汇总表"""
    __tablename__ = "daily_summaries"

    id = Column(Integer, primary_key=True, autoincrement=True)
    summary_date = Column(DateTime, nullable=False)
    group_id = Column(String(50), nullable=False)
    summary_text = Column(Text, nullable=False)
    content_count = Column(Integer, default=0)
    topics = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)


class RAGQuery(Base):
    """RAG 检索日志表"""
    __tablename__ = "rag_queries"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(String(50), nullable=False)
    query = Column(String(500), nullable=False)
    retrieved_content_ids = Column(Text)
    relevance_scores = Column(Text)
    timestamp = Column(DateTime, default=datetime.utcnow)


class DatabaseManager:
    """数据库管理器"""

    def __init__(self, db_path: str):
        self.db_path = db_path
        self.engine = None
        self.session_factory = None

    async def initialize(self):
        """初始化数据库"""
        self.engine = create_engine(f"sqlite:///{self.db_path}", echo=False, pool_pre_ping=True)
        Base.metadata.create_all(self.engine)
        self.session_factory = sessionmaker(bind=self.engine)

    async def close(self):
        """关闭数据库连接"""
        if self.engine:
            self.engine.dispose()

    def _get_session(self):
        return self.session_factory()

    def _generate_hash(self, title: str, url: str) -> str:
        return hashlib.md5(f"{title}:{url}".encode()).hexdigest()

    async def store_contents(self, contents: List[Dict], keyword: str) -> List[int]:
        """存储搜索内容"""
        session = self._get_session()
        content_ids = []
        try:
            for content in contents:
                content_hash = self._generate_hash(content["title"], content["url"])
                existing = session.query(SearchContent).filter_by(content_hash=content_hash).first()

                if existing:
                    if content.get("rerank_score"):
                        existing.rerank_score = content["rerank_score"]
                    content_ids.append(existing.id)
                else:
                    new_content = SearchContent(
                        content_hash=content_hash,
                        title=content["title"],
                        snippet=content.get("snippet", ""),
                        url=content["url"],
                        source_engine=content.get("source_engine", "unknown"),
                        search_keyword=keyword,
                        publish_date=content.get("publish_date"),
                        rerank_score=content.get("rerank_score", 0.0),
                        category=content.get("category"),
                        importance_score=content.get("importance_score", 0.0),
                    )
                    session.add(new_content)
                    session.flush()
                    content_ids.append(new_content.id)

            session.commit()
            return content_ids
        except Exception as e:
            session.rollback()
            raise e
        finally:
            session.close()

    async def record_search(self, user_id: str, group_id: str, query: str, search_type: str, results_count: int):
        session = self._get_session()
        try:
            history = SearchHistory(
                user_id=user_id, group_id=group_id, query=query,
                search_type=search_type, results_count=results_count,
            )
            session.add(history)
            session.commit()
        except Exception as e:
            session.rollback()
            raise e
        finally:
            session.close()

    async def get_search_history(self, user_id: str, limit: int = 10) -> List[Dict]:
        session = self._get_session()
        try:
            results = session.query(SearchHistory).filter_by(user_id=user_id)\
                .order_by(SearchHistory.timestamp.desc()).limit(limit).all()
            return [
                {"query": r.query, "search_type": r.search_type,
                 "results_count": r.results_count, "timestamp": r.timestamp.strftime("%Y-%m-%d %H:%M")}
                for r in results
            ]
        finally:
            session.close()

    async def clear_search_history(self, user_id: str):
        session = self._get_session()
        try:
            session.query(SearchHistory).filter_by(user_id=user_id).delete()
            session.commit()
        except Exception as e:
            session.rollback()
            raise e
        finally:
            session.close()

    async def add_favorite(self, user_id: str, content_id: int, note: str = None):
        session = self._get_session()
        try:
            existing = session.query(Favorite).filter_by(user_id=user_id, content_id=content_id).first()
            if existing:
                return False
            session.add(Favorite(user_id=user_id, content_id=content_id, note=note))
            session.commit()
            return True
        except Exception as e:
            session.rollback()
            raise e
        finally:
            session.close()

    async def get_favorites(self, user_id: str) -> List[Dict]:
        session = self._get_session()
        try:
            results = session.query(Favorite, SearchContent)\
                .join(SearchContent, Favorite.content_id == SearchContent.id)\
                .filter(Favorite.user_id == user_id)\
                .order_by(Favorite.created_at.desc()).all()
            return [
                {"id": fav.id, "title": content.title, "url": content.url,
                 "snippet": content.snippet, "note": fav.note,
                 "created_at": fav.created_at.strftime("%Y-%m-%d %H:%M")}
                for fav, content in results
            ]
        finally:
            session.close()

    async def get_content_by_id(self, content_id: int) -> Optional[Dict]:
        session = self._get_session()
        try:
            content = session.query(SearchContent).filter_by(id=content_id).first()
            if not content:
                return None
            return {
                "id": content.id, "title": content.title, "snippet": content.snippet,
                "url": content.url, "source_engine": content.source_engine,
                "search_keyword": content.search_keyword, "rerank_score": content.rerank_score,
                "category": content.category, "crawled_at": content.crawled_at.strftime("%Y-%m-%d %H:%M"),
            }
        finally:
            session.close()

    async def get_contents_by_ids(self, content_ids: List[int]) -> List[Dict]:
        session = self._get_session()
        try:
            contents = session.query(SearchContent).filter(SearchContent.id.in_(content_ids)).all()
            return [
                {"id": c.id, "title": c.title, "snippet": c.snippet,
                 "url": c.url, "source_engine": c.source_engine, "rerank_score": c.rerank_score}
                for c in contents
            ]
        finally:
            session.close()

    async def get_today_contents(self, group_id: str = None) -> List[Dict]:
        session = self._get_session()
        try:
            today = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
            contents = session.query(SearchContent).filter(SearchContent.crawled_at >= today)\
                .order_by(SearchContent.crawled_at.desc()).all()
            return [
                {"id": c.id, "title": c.title, "snippet": c.snippet, "url": c.url,
                 "source_engine": c.source_engine, "search_keyword": c.search_keyword,
                 "rerank_score": c.rerank_score, "category": c.category}
                for c in contents
            ]
        finally:
            session.close()

    async def save_daily_summary(self, group_id: str, summary_text: str, content_count: int, topics: List[str]):
        session = self._get_session()
        try:
            session.add(DailySummary(
                summary_date=datetime.utcnow(), group_id=group_id,
                summary_text=summary_text, content_count=content_count,
                topics=json.dumps(topics, ensure_ascii=False),
            ))
            session.commit()
        except Exception as e:
            session.rollback()
            raise e
        finally:
            session.close()

    async def get_today_summary(self, group_id: str) -> Optional[str]:
        session = self._get_session()
        try:
            today = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
            summary = session.query(DailySummary)\
                .filter(DailySummary.group_id == group_id, DailySummary.summary_date >= today)\
                .order_by(DailySummary.created_at.desc()).first()
            return summary.summary_text if summary else None
        finally:
            session.close()

    async def record_rag_query(self, user_id: str, query: str, results: List[Dict]):
        session = self._get_session()
        try:
            content_ids = [r.get("id") for r in results if r.get("id")]
            scores = [r.get("score", 0) for r in results]
            session.add(RAGQuery(
                user_id=user_id, query=query,
                retrieved_content_ids=json.dumps(content_ids),
                relevance_scores=json.dumps(scores),
            ))
            session.commit()
        except Exception as e:
            session.rollback()
            raise e
        finally:
            session.close()

    async def get_stats(self, user_id: str, group_id: str) -> Dict:
        session = self._get_session()
        try:
            today = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
            return {
                "total_searches": session.query(SearchHistory).count(),
                "total_contents": session.query(SearchContent).count(),
                "total_favorites": session.query(Favorite).filter_by(user_id=user_id).count(),
                "total_rag_queries": session.query(RAGQuery).count(),
                "today_searches": session.query(SearchHistory).filter(SearchHistory.timestamp >= today).count(),
            }
        finally:
            session.close()

    async def get_scheduled_tasks(self, user_id: str = None) -> List[Dict]:
        session = self._get_session()
        try:
            query = session.query(ScheduledTask)
            if user_id:
                query = query.filter_by(user_id=user_id)
            tasks = query.order_by(ScheduledTask.created_at.desc()).all()
            return [
                {"id": t.id, "user_id": t.user_id, "group_id": t.group_id,
                 "task_name": t.task_name, "keywords": json.loads(t.keywords),
                 "schedule_time": t.schedule_time, "is_enabled": t.is_enabled,
                 "last_run_at": t.last_run_at.strftime("%Y-%m-%d %H:%M") if t.last_run_at else None,
                 "created_at": t.created_at.strftime("%Y-%m-%d %H:%M")}
                for t in tasks
            ]
        finally:
            session.close()

    async def create_scheduled_task(self, user_id: str, group_id: str, task_name: str,
                                    keywords: List[str], schedule_time: str) -> int:
        session = self._get_session()
        try:
            task = ScheduledTask(
                user_id=user_id, group_id=group_id, task_name=task_name,
                keywords=json.dumps(keywords, ensure_ascii=False), schedule_time=schedule_time,
            )
            session.add(task)
            session.commit()
            return task.id
        except Exception as e:
            session.rollback()
            raise e
        finally:
            session.close()

    async def update_scheduled_task(self, task_id: int, **kwargs) -> bool:
        session = self._get_session()
        try:
            task = session.query(ScheduledTask).filter_by(id=task_id).first()
            if not task:
                return False
            for key, value in kwargs.items():
                if hasattr(task, key):
                    setattr(task, key, value)
            session.commit()
            return True
        except Exception as e:
            session.rollback()
            raise e
        finally:
            session.close()

    async def delete_scheduled_task(self, task_id: int) -> bool:
        session = self._get_session()
        try:
            task = session.query(ScheduledTask).filter_by(id=task_id).first()
            if not task:
                return False
            session.delete(task)
            session.commit()
            return True
        except Exception as e:
            session.rollback()
            raise e
        finally:
            session.close()
