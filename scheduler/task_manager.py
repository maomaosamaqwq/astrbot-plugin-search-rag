"""
定时任务管理器
"""

import asyncio
from datetime import datetime
from typing import Any, Dict, List, Optional

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger
from astrbot.api import logger


class TaskManager:
    """定时任务管理器"""

    def __init__(self, config: Dict[str, Any], search_aggregator, db):
        self.config = config
        self.search_aggregator = search_aggregator
        self.db = db
        self.scheduler = AsyncIOScheduler(timezone="Asia/Shanghai")
        self.running_tasks: Dict[int, Any] = {}

    async def start(self):
        """启动定时任务管理器"""
        try:
            self.scheduler.start()
            logger.info("定时任务管理器已启动")
            await self._load_saved_tasks()
        except Exception as e:
            logger.error(f"启动定时任务管理器失败: {e}")

    async def stop(self):
        """停止定时任务管理器"""
        try:
            self.scheduler.shutdown()
            logger.info("定时任务管理器已停止")
        except Exception as e:
            logger.error(f"停止定时任务管理器失败: {e}")

    async def _load_saved_tasks(self):
        """加载已保存的任务"""
        try:
            tasks = await self.db.get_scheduled_tasks()
            for task in tasks:
                if task["is_enabled"]:
                    await self._add_job_to_scheduler(task)
            logger.info(f"已加载 {len(tasks)} 个定时任务")
        except Exception as e:
            logger.error(f"加载定时任务失败: {e}")

    async def add_task(self, user_id: str, group_id: str, task_name: str,
                       keywords: List[str], schedule_time: str) -> Optional[int]:
        """添加定时任务"""
        try:
            task_id = await self.db.create_scheduled_task(
                user_id=user_id, group_id=group_id,
                task_name=task_name, keywords=keywords, schedule_time=schedule_time,
            )

            task_data = {
                "id": task_id, "user_id": user_id, "group_id": group_id,
                "task_name": task_name, "keywords": keywords,
                "schedule_time": schedule_time, "is_enabled": True,
            }
            await self._add_job_to_scheduler(task_data)

            logger.info(f"已添加定时任务: {task_name} (ID: {task_id})")
            return task_id
        except Exception as e:
            logger.error(f"添加定时任务失败: {e}")
            return None

    async def _add_job_to_scheduler(self, task_data: Dict):
        """将任务添加到调度器"""
        task_id = task_data["id"]
        trigger = self._parse_schedule(task_data["schedule_time"])

        if trigger:
            self.scheduler.add_job(
                self._execute_task,
                trigger=trigger,
                args=[task_data],
                id=f"task_{task_id}",
                name=task_data["task_name"],
                replace_existing=True,
            )
            self.running_tasks[task_id] = True

    def _parse_schedule(self, schedule_time: str):
        """解析调度时间"""
        try:
            parts = schedule_time.strip().split()
            if len(parts) == 5:
                return CronTrigger(
                    minute=parts[0], hour=parts[1],
                    day=parts[2], month=parts[3], day_of_week=parts[4],
                )
            if ":" in schedule_time:
                return IntervalTrigger(hours=6)
            return None
        except Exception as e:
            logger.error(f"解析调度时间失败: {e}")
            return None

    async def _execute_task(self, task_data: Dict):
        """执行定时任务"""
        task_id = task_data["id"]
        task_name = task_data["task_name"]
        keywords = task_data["keywords"]

        logger.info(f"开始执行定时任务: {task_name} (ID: {task_id})")

        try:
            await self.db.update_scheduled_task(task_id, last_run_at=datetime.utcnow())

            all_results = []
            for keyword in keywords:
                results = await self.search_aggregator.search(keyword)
                all_results.extend(results)

            unique_results = self._deduplicate(all_results)

            if unique_results:
                await self.db.store_contents(unique_results, ", ".join(keywords))

            logger.info(f"定时任务完成: {task_name}, 搜索到 {len(unique_results)} 条结果")
        except Exception as e:
            logger.error(f"执行定时任务失败: {e}")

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

    async def remove_task(self, task_id: int) -> bool:
        """删除定时任务"""
        try:
            job_id = f"task_{task_id}"
            if self.scheduler.get_job(job_id):
                self.scheduler.remove_job(job_id)
            self.running_tasks.pop(task_id, None)
            await self.db.delete_scheduled_task(task_id)
            logger.info(f"已删除定时任务: {task_id}")
            return True
        except Exception as e:
            logger.error(f"删除定时任务失败: {e}")
            return False

    async def enable_task(self, task_id: int) -> bool:
        """启用定时任务"""
        try:
            await self.db.update_scheduled_task(task_id, is_enabled=True)
            tasks = await self.db.get_scheduled_tasks()
            task = next((t for t in tasks if t["id"] == task_id), None)
            if task:
                await self._add_job_to_scheduler(task)
            logger.info(f"已启用定时任务: {task_id}")
            return True
        except Exception as e:
            logger.error(f"启用定时任务失败: {e}")
            return False

    async def disable_task(self, task_id: int) -> bool:
        """禁用定时任务"""
        try:
            job_id = f"task_{task_id}"
            if self.scheduler.get_job(job_id):
                self.scheduler.remove_job(job_id)
            self.running_tasks.pop(task_id, None)
            await self.db.update_scheduled_task(task_id, is_enabled=False)
            logger.info(f"已禁用定时任务: {task_id}")
            return True
        except Exception as e:
            logger.error(f"禁用定时任务失败: {e}")
            return False

    async def get_task_list(self, user_id: str = None) -> List[Dict]:
        """获取任务列表"""
        return await self.db.get_scheduled_tasks(user_id)

    async def trigger_task(self, task_id: int) -> bool:
        """手动触发任务"""
        try:
            tasks = await self.db.get_scheduled_tasks()
            task = next((t for t in tasks if t["id"] == task_id), None)
            if task:
                await self._execute_task(task)
                return True
            return False
        except Exception as e:
            logger.error(f"手动触发任务失败: {e}")
            return False
