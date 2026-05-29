"""
搜索引擎基类
"""

from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Any
from pydantic import BaseModel
import httpx
from bs4 import BeautifulSoup
from astrbot.api import logger


class SearchResult(BaseModel):
    """搜索结果"""
    title: str
    url: str
    snippet: str = ""
    source_engine: str = ""
    publish_date: Optional[str] = None
    extra: Dict[str, Any] = {}


class SearchEngineBase(ABC):
    """搜索引擎基类"""

    def __init__(self, name: str, url: str, param_name: str = "q"):
        self.name = name
        self.url = url
        self.param_name = param_name
        self.client = httpx.AsyncClient(
            timeout=30.0,
            follow_redirects=True,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            }
        )

    async def search(self, keyword: str, max_results: int = 10) -> List[SearchResult]:
        """
        执行搜索

        Args:
            keyword: 搜索关键词
            max_results: 最大结果数

        Returns:
            搜索结果列表
        """
        try:
            # 构建搜索 URL
            search_url = self._build_search_url(keyword)

            # 发送请求
            response = await self.client.get(search_url)
            response.raise_for_status()

            # 解析结果
            results = self._parse_results(response.text, max_results)

            # 设置来源引擎
            for result in results:
                result.source_engine = self.name

            return results

        except Exception as e:
            logger.error(f"{self.name} 搜索失败: {e}")
            return []

    @abstractmethod
    def _build_search_url(self, keyword: str) -> str:
        """构建搜索 URL"""
        pass

    @abstractmethod
    def _parse_results(self, html: str, max_results: int) -> List[SearchResult]:
        """解析搜索结果"""
        pass

    async def close(self):
        """关闭客户端"""
        await self.client.aclose()


class BaiduSearchEngine(SearchEngineBase):
    """百度搜索引擎"""

    def __init__(self):
        super().__init__(
            name="baidu",
            url="https://www.baidu.com/s",
            param_name="wd"
        )

    def _build_search_url(self, keyword: str) -> str:
        return f"{self.url}?{self.param_name}={keyword}"

    def _parse_results(self, html: str, max_results: int) -> List[SearchResult]:
        soup = BeautifulSoup(html, "lxml")
        results = []

        # 查找搜索结果容器
        result_divs = soup.find_all("div", class_="result")

        for div in result_divs[:max_results]:
            try:
                # 提取标题
                title_tag = div.find("h3")
                if not title_tag:
                    continue
                title = title_tag.get_text(strip=True)

                # 提取链接
                link_tag = title_tag.find("a")
                if not link_tag:
                    continue
                url = link_tag.get("href", "")

                # 提取摘要
                snippet_tag = div.find("span", class_="content-right_8Zs40")
                if not snippet_tag:
                    snippet_tag = div.find("div", class_="c-abstract")
                snippet = snippet_tag.get_text(strip=True) if snippet_tag else ""

                results.append(SearchResult(
                    title=title,
                    url=url,
                    snippet=snippet
                ))

            except Exception as e:
                logger.warning(f"解析百度结果失败: {e}")
                continue

        return results


class GoogleSearchEngine(SearchEngineBase):
    """Google 搜索引擎"""

    def __init__(self):
        super().__init__(
            name="google",
            url="https://www.google.com/search",
            param_name="q"
        )

    def _build_search_url(self, keyword: str) -> str:
        return f"{self.url}?{self.param_name}={keyword}"

    def _parse_results(self, html: str, max_results: int) -> List[SearchResult]:
        soup = BeautifulSoup(html, "lxml")
        results = []

        # 查找搜索结果容器
        result_divs = soup.find_all("div", class_="g")

        for div in result_divs[:max_results]:
            try:
                # 提取标题
                title_tag = div.find("h3")
                if not title_tag:
                    continue
                title = title_tag.get_text(strip=True)

                # 提取链接
                link_tag = div.find("a")
                if not link_tag:
                    continue
                url = link_tag.get("href", "")

                # 提取摘要
                snippet_tag = div.find("div", class_="VwiC3b")
                snippet = snippet_tag.get_text(strip=True) if snippet_tag else ""

                results.append(SearchResult(
                    title=title,
                    url=url,
                    snippet=snippet
                ))

            except Exception as e:
                logger.warning(f"解析 Google 结果失败: {e}")
                continue

        return results


class BingSearchEngine(SearchEngineBase):
    """必应搜索引擎"""

    def __init__(self):
        super().__init__(
            name="bing",
            url="https://www.bing.com/search",
            param_name="q"
        )

    def _build_search_url(self, keyword: str) -> str:
        return f"{self.url}?{self.param_name}={keyword}"

    def _parse_results(self, html: str, max_results: int) -> List[SearchResult]:
        soup = BeautifulSoup(html, "lxml")
        results = []

        # 查找搜索结果容器
        result_lis = soup.find_all("li", class_="b_algo")

        for li in result_lis[:max_results]:
            try:
                # 提取标题
                title_tag = li.find("h2")
                if not title_tag:
                    continue
                title = title_tag.get_text(strip=True)

                # 提取链接
                link_tag = title_tag.find("a")
                if not link_tag:
                    continue
                url = link_tag.get("href", "")

                # 提取摘要
                snippet_tag = li.find("p")
                snippet = snippet_tag.get_text(strip=True) if snippet_tag else ""

                results.append(SearchResult(
                    title=title,
                    url=url,
                    snippet=snippet
                ))

            except Exception as e:
                logger.warning(f"解析必应结果失败: {e}")
                continue

        return results


class GitHubSearchEngine(SearchEngineBase):
    """GitHub 搜索引擎"""

    def __init__(self):
        super().__init__(
            name="github",
            url="https://github.com/search",
            param_name="q"
        )

    def _build_search_url(self, keyword: str) -> str:
        return f"{self.url}?{self.param_name}={keyword}&type=repositories"

    def _parse_results(self, html: str, max_results: int) -> List[SearchResult]:
        soup = BeautifulSoup(html, "lxml")
        results = []

        # 查找搜索结果容器
        result_divs = soup.find_all("div", class_="search-title")

        for div in result_divs[:max_results]:
            try:
                # 提取标题
                title_tag = div.find("a")
                if not title_tag:
                    continue
                title = title_tag.get_text(strip=True)
                url = "https://github.com" + title_tag.get("href", "")

                # 提取描述
                snippet = ""
                parent = div.parent
                if parent:
                    desc_tag = parent.find("p")
                    if desc_tag:
                        snippet = desc_tag.get_text(strip=True)

                results.append(SearchResult(
                    title=title,
                    url=url,
                    snippet=snippet
                ))

            except Exception as e:
                logger.warning(f"解析 GitHub 结果失败: {e}")
                continue

        return results


class StackOverflowSearchEngine(SearchEngineBase):
    """Stack Overflow 搜索引擎"""

    def __init__(self):
        super().__init__(
            name="stackoverflow",
            url="https://stackoverflow.com/search",
            param_name="q"
        )

    def _build_search_url(self, keyword: str) -> str:
        return f"{self.url}?{self.param_name}={keyword}"

    def _parse_results(self, html: str, max_results: int) -> List[SearchResult]:
        soup = BeautifulSoup(html, "lxml")
        results = []

        # 查找搜索结果容器
        result_divs = soup.find_all("div", class_="search-result")

        for div in result_divs[:max_results]:
            try:
                # 提取标题
                title_tag = div.find("a", class_="question-hyperlink")
                if not title_tag:
                    continue
                title = title_tag.get_text(strip=True)
                url = "https://stackoverflow.com" + title_tag.get("href", "")

                # 提取摘要
                snippet_tag = div.find("div", class_="excerpt")
                snippet = snippet_tag.get_text(strip=True) if snippet_tag else ""

                results.append(SearchResult(
                    title=title,
                    url=url,
                    snippet=snippet
                ))

            except Exception as e:
                logger.warning(f"解析 Stack Overflow 结果失败: {e}")
                continue

        return results


class ArxivSearchEngine(SearchEngineBase):
    """arXiv 搜索引擎"""

    def __init__(self):
        super().__init__(
            name="arxiv",
            url="https://arxiv.org/search",
            param_name="query"
        )

    def _build_search_url(self, keyword: str) -> str:
        return f"{self.url}?{self.param_name}={keyword}&searchtype=all"

    def _parse_results(self, html: str, max_results: int) -> List[SearchResult]:
        soup = BeautifulSoup(html, "lxml")
        results = []

        # 查找搜索结果容器
        result_divs = soup.find_all("li", class_="arxiv-result")

        for div in result_divs[:max_results]:
            try:
                # 提取标题
                title_tag = div.find("p", class_="title")
                if not title_tag:
                    continue
                title = title_tag.get_text(strip=True)

                # 提取链接
                link_tag = div.find("a", class_="abs-link")
                if not link_tag:
                    continue
                url = link_tag.get("href", "")

                # 提取摘要
                snippet_tag = div.find("span", class_="abstract-full")
                if not snippet_tag:
                    snippet_tag = div.find("span", class_="abstract-short")
                snippet = snippet_tag.get_text(strip=True) if snippet_tag else ""

                results.append(SearchResult(
                    title=title,
                    url=url,
                    snippet=snippet
                ))

            except Exception as e:
                logger.warning(f"解析 arXiv 结果失败: {e}")
                continue

        return results


# 搜索引擎工厂
SEARCH_ENGINES = {
    "baidu": BaiduSearchEngine,
    "google": GoogleSearchEngine,
    "bing": BingSearchEngine,
    "github": GitHubSearchEngine,
    "stackoverflow": StackOverflowSearchEngine,
    "arxiv": ArxivSearchEngine,
}


def get_search_engine(name: str) -> Optional[SearchEngineBase]:
    """获取搜索引擎实例"""
    engine_class = SEARCH_ENGINES.get(name)
    if engine_class:
        return engine_class()
    return None
