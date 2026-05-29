"""
AstrBot 智能搜索 RAG 插件

功能特性：
- 定时自动搜索：用户设定时间，自动使用所有配置的搜索引擎搜索最新内容
- 每日内容汇总：自动聚合今天的最新内容
- 重排序模型集成：使用 reranking 模型对搜索结果重新排序
- 嵌入模型集成：使用 embedding 模型对内容进行整理归纳和向量化
- AI 检索工具：提供工具让 AI 可以检索所有搜索到的内容（RAG 检索）
"""

__version__ = "1.0.0"
__author__ = "Your Name"
__description__ = "定时搜索、内容汇总、RAG 检索插件"

from .main import SearchRAGPlugin

__all__ = ["SearchRAGPlugin"]
