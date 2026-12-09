"""MCP 客户端（对应 Java 的 spring-ai-starter-mcp-client）。

从 mcp-servers.json 读取服务配置，支持 stdio（本地进程）与 sse（远程地址）两种传输。
"""
from __future__ import annotations

import json
import logging
from functools import lru_cache
from typing import Any

from ..config import get_settings

logger = logging.getLogger("app.mcp.client")


def _normalize(servers: dict[str, Any]) -> dict[str, Any]:
    """把 Java 版 mcpServers 配置转成 langchain-mcp-adapters 需要的连接结构。"""
    connections: dict[str, Any] = {}
    for name, config in servers.items():
        if not isinstance(config, dict):
            continue
        if config.get("command"):
            connections[name] = {
                "command": config["command"],
                "args": config.get("args", []),
                "env": config.get("env", {}),
                "transport": "stdio",
            }
        elif config.get("url"):
            connections[name] = {"url": config["url"], "transport": "sse"}
        elif config.get("transport") == "streamable_http" and config.get("url"):
            connections[name] = config
        else:
            logger.warning("跳过无法识别的 MCP 服务配置: %s", name)
    return connections


def load_connections() -> dict[str, Any]:
    settings = get_settings()
    path = settings.mcp_config_file
    if not path.exists():
        logger.warning("MCP 配置文件不存在: %s", path)
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        logger.error("MCP 配置解析失败: %s", exc)
        return {}
    return _normalize(payload.get("mcpServers", {}))


@lru_cache(maxsize=1)
def _client_factory(connections_key: str):
    """按配置内容缓存客户端，避免重复读取文件。"""
    from langchain_mcp_adapters.client import MultiServerMCPClient

    return MultiServerMCPClient(load_connections())


async def get_mcp_tools() -> list:
    """返回 MCP 服务暴露的全部工具（LangChain BaseTool 列表）。"""
    settings = get_settings()
    if not settings.mcp_enabled:
        logger.info("MCP 未启用（MCP_ENABLED=false）")
        return []

    connections = load_connections()
    if not connections:
        return []

    client = _client_factory(json.dumps(connections, sort_keys=True, ensure_ascii=False))
    try:
        tools = await client.get_tools()
    except Exception as exc:
        logger.error("加载 MCP 工具失败: %s", exc)
        return []
    logger.info("MCP 工具加载完成: %d 个（%s）", len(tools), ", ".join(connections))
    return tools
