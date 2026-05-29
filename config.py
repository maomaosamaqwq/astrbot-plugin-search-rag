"""
插件配置辅助模块

AstrBot 使用 AstrBotConfig（字典类型）存储配置，WebUI 通过 _conf_schema.json 定义表单。
本模块提供辅助函数，方便从字典中读取配置并提供默认值。
"""

from typing import Any, Dict, List


# 默认配置值
DEFAULTS = {
    "search_engines": {
        "default": "baidu",
        "available": "baidu,google,bing",
    },
    "scheduler": {
        "enabled": True,
        "search_times": "08:00,12:00,18:00",
        "keywords": "",
        "summary_time": "20:00",
    },
    "rerank": {
        "enabled": True,
        "provider_id": "",
        "threshold": 0.5,
    },
    "rag": {
        "enabled": True,
        "top_k": 5,
        "similarity_threshold": 0.6,
    },
    "safety": {
        "filter_enabled": True,
        "blocked_keywords": "色情\n暴力\n赌博\n违法",
        "rate_limit": 10,
    },
    "display": {
        "format": "card",
        "max_results": 5,
        "show_snippet": True,
        "show_url": True,
        "show_score": True,
    },
}


def get_config(config: Dict[str, Any], key: str, default: Any = None) -> Any:
    """从配置字典中获取值，支持嵌套 key（用 . 分隔）"""
    keys = key.split(".")
    val = config
    for k in keys:
        if isinstance(val, dict):
            val = val.get(k, None)
        else:
            return default
    return val if val is not None else default


def get_section(config: Dict[str, Any], section: str) -> Dict[str, Any]:
    """获取配置的一个子节，并与默认值合并"""
    defaults = DEFAULTS.get(section, {})
    section_val = config.get(section, {})
    if not isinstance(section_val, dict):
        section_val = {}
    merged = {**defaults, **section_val}
    return merged


def get_available_engines(config: Dict[str, Any]) -> List[str]:
    """获取启用的搜索引擎列表"""
    section = get_section(config, "search_engines")
    available = section.get("available", "baidu,google,bing")
    if isinstance(available, str):
        return [e.strip() for e in available.split(",") if e.strip()]
    return available


def get_search_keywords(config: Dict[str, Any]) -> List[str]:
    """获取搜索关键词列表"""
    section = get_section(config, "scheduler")
    keywords = section.get("keywords", "")
    if isinstance(keywords, str):
        return [k.strip() for k in keywords.split("\n") if k.strip()]
    return keywords


def get_blocked_keywords(config: Dict[str, Any]) -> List[str]:
    """获取敏感词列表"""
    section = get_section(config, "safety")
    keywords = section.get("blocked_keywords", "")
    if isinstance(keywords, str):
        return [k.strip() for k in keywords.split("\n") if k.strip()]
    return keywords
