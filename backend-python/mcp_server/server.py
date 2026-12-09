"""图片搜索 MCP 服务端（对应 Java 的 yu-image-search-mcp-server）。

以 stdio 方式被主服务加载：`uv run python -m mcp_server.server`
"""
from __future__ import annotations

import logging

from mcp.server.fastmcp import FastMCP

from .tools import search_image as _search_image

logging.basicConfig(level=logging.INFO)

mcp = FastMCP("yu-image-search")


@mcp.tool(description="search image from web")
async def search_image(query: str) -> str:
    """按关键词搜索网络图片，返回逗号分隔的图片直链。"""
    return await _search_image(query)


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
