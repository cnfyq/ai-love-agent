"""yu-image-search-mcp-server 的 Python 版：Pexels 图片搜索工具。"""
from __future__ import annotations

import logging

import httpx

from .config import PEXELS_API_KEY, PEXELS_URL, REQUEST_TIMEOUT

logger = logging.getLogger("mcp_server.image_search")


async def search_medium_images(query: str, count: int = 5) -> list[str]:
    """调用 Pexels 搜索中等尺寸图片，返回图片地址列表。"""
    if not PEXELS_API_KEY or PEXELS_API_KEY.startswith("你的"):
        raise RuntimeError("未配置 PEXELS_API_KEY，无法搜索图片")

    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
        response = await client.get(
            PEXELS_URL,
            headers={"Authorization": PEXELS_API_KEY},
            params={"query": query, "per_page": count},
        )
        response.raise_for_status()
        payload = response.json()

    urls: list[str] = []
    for photo in payload.get("photos", [])[:count]:
        medium = (photo.get("src") or {}).get("medium")
        if medium:
            urls.append(medium)
    return urls


async def search_image(query: str) -> str:
    """MCP 工具入口：对应 Java 的 ImageSearchTool.searchImage。"""
    try:
        return ",".join(await search_medium_images(query))
    except Exception as exc:
        logger.warning("图片搜索失败: %s", exc)
        return f"Error search image: {exc}"
