"""
定时任务 API 接口
"""

from typing import Dict, List, Optional, Any
from astrbot.api import logger


class ScheduleAPI:
    """定时任务 API 接口"""

    def __init__(self, task_manager, db):
        self.task_manager = task_manager
        self.db = db

    async def add_task(self, user_id: str, group_id: str, task_name: str,
                      keywords: List[str], schedule_time: str) -> Dict:
        """
        添加定时任务

        Args:
            user_id: 用户 ID
            group_id: 群组 ID
            task_name: 任务名称
            keywords: 搜索关键词列表
            schedule_time: 调度时间

        Returns:
            任务信息
        """
        try:
            task_id = await self.task_manager.add_task(
                user_id=user_id,
                group_id=group_id,
                task_name=task_name,
                keywords=keywords,
                schedule_time=schedule_time
            )

            if task_id:
                return {
                    "success": True,
                    "task_id": task_id,
                    "message": f"定时任务 '{task_name}' 已添加"
                }
            else:
                return {
                    "success": False,
                    "error": "添加任务失败"
                }

        except Exception as e:
            logger.error(f"添加定时任务 API 调用失败: {e}")
            return {
                "success": False,
                "error": str(e)
            }

    async def remove_task(self, task_id: int) -> Dict:
        """
        删除定时任务

        Args:
            task_id: 任务 ID

        Returns:
            操作结果
        """
        try:
            success = await self.task_manager.remove_task(task_id)

            if success:
                return {
                    "success": True,
                    "message": f"定时任务 {task_id} 已删除"
                }
            else:
                return {
                    "success": False,
                    "error": "删除任务失败"
                }

        except Exception as e:
            logger.error(f"删除定时任务 API 调用失败: {e}")
            return {
                "success": False,
                "error": str(e)
            }

    async def enable_task(self, task_id: int) -> Dict:
        """
        启用定时任务

        Args:
            task_id: 任务 ID

        Returns:
            操作结果
        """
        try:
            success = await self.task_manager.enable_task(task_id)

            if success:
                return {
                    "success": True,
                    "message": f"定时任务 {task_id} 已启用"
                }
            else:
                return {
                    "success": False,
                    "error": "启用任务失败"
                }

        except Exception as e:
            logger.error(f"启用定时任务 API 调用失败: {e}")
            return {
                "success": False,
                "error": str(e)
            }

    async def disable_task(self, task_id: int) -> Dict:
        """
        禁用定时任务

        Args:
            task_id: 任务 ID

        Returns:
            操作结果
        """
        try:
            success = await self.task_manager.disable_task(task_id)

            if success:
                return {
                    "success": True,
                    "message": f"定时任务 {task_id} 已禁用"
                }
            else:
                return {
                    "success": False,
                    "error": "禁用任务失败"
                }

        except Exception as e:
            logger.error(f"禁用定时任务 API 调用失败: {e}")
            return {
                "success": False,
                "error": str(e)
            }

    async def get_task_list(self, user_id: str = None) -> Dict:
        """
        获取任务列表

        Args:
            user_id: 用户 ID（可选）

        Returns:
            任务列表
        """
        try:
            tasks = await self.task_manager.get_task_list(user_id)

            return {
                "success": True,
                "tasks": tasks,
                "total": len(tasks)
            }

        except Exception as e:
            logger.error(f"获取任务列表 API 调用失败: {e}")
            return {
                "success": False,
                "error": str(e),
                "tasks": []
            }

    async def trigger_task(self, task_id: int) -> Dict:
        """
        手动触发任务

        Args:
            task_id: 任务 ID

        Returns:
            操作结果
        """
        try:
            success = await self.task_manager.trigger_task(task_id)

            if success:
                return {
                    "success": True,
                    "message": f"定时任务 {task_id} 已触发"
                }
            else:
                return {
                    "success": False,
                    "error": "触发任务失败"
                }

        except Exception as e:
            logger.error(f"触发定时任务 API 调用失败: {e}")
            return {
                "success": False,
                "error": str(e)
            }
