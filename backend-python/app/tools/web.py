"""资源下载 / 网页抓取 / 联网搜索工具，用 LangChain `@tool` 定义。

对应 ResourceDownloadTool、WebScrapingTool、WebSearchTool。
"""
from __future__ import annotations

import logging
from pathlib import Path

import httpx
from langchain_core.tools import tool
from pydantic import BaseModel, Field

from ..config import get_settings
from .base import ToolRegistry

logger = logging.getLogger("app.tools.web")

SEARCH_API_URL = "https://www.searchapi.io/api/v1/search"
_TIMEOUT = httpx.Timeout(20.0, connect=10.0)


class DownloadArgs(BaseModel):
    url: str = Field(description="URL of the resource to download")
    fileName: str = Field(description="Name of the file to save the downloaded resource")


class ScrapeArgs(BaseModel):
    url: str = Field(description="URL of the web page to scrape")


class SearchArgs(BaseModel):
    query: str = Field(description="Search query keyword")


@tool("downloadResource", args_schema=DownloadArgs)
async def download_resource(url: str, fileName: str) -> str:  # noqa: N803
    """Download a resource from a given URL"""
    directory = get_settings().tmp_dir / "download"
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / Path(fileName).name
    try:
        async with httpx.AsyncClient(timeout=_TIMEOUT, follow_redirects=True) as client:
            async with client.stream("GET", url) as response:
                response.raise_for_status()
                with path.open("wb") as fp:
                    async for chunk in response.aiter_bytes(8192):
                        fp.write(chunk)
        return f"Resource downloaded successfully to: {path}"
    except Exception as exc:
        logger.warning("下载资源失败: %s", exc)
        return f"Error downloading resource: {exc}"


@tool("scrapeWebPage", args_schema=ScrapeArgs)
async def scrape_web_page(url: str) -> str:
    """Scrape the content of a web page"""
    try:
        async with httpx.AsyncClient(timeout=_TIMEOUT, follow_redirects=True) as client:
            response = await client.get(url, headers={"User-Agent": "Mozilla/5.0"})
            response.raise_for_status()
            return response.text
    except Exception as exc:
        logger.warning("抓取网页失败: %s", exc)
        return f"Error scraping web page: {exc}"


@tool("searchWeb", args_schema=SearchArgs)
async def search_web(query: str) -> str:
    """Search for information from Baidu Search Engine"""
    settings = get_settings()
    if not settings.search_enabled:
        return "Error searching Baidu: 未配置 SEARCH_API_KEY，联网搜索不可用"
    try:
        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            response = await client.get(
                SEARCH_API_URL,
                params={"q": query, "api_key": settings.search_api_key, "engine": "baidu"},
            )
            response.raise_for_status()
            data = response.json()
        results = data.get("organic_results") or []
        return ",".join(str(item) for item in results[:5])
    except Exception as exc:
        logger.warning("搜索失败: %s", exc)
        return f"Error searching Baidu: {exc}"


def register(registry: ToolRegistry) -> None:
    registry.register(download_resource)
    registry.register(scrape_web_page)
    registry.register(search_web)
