"""AI 接口控制器：只做参数解析、调用服务、格式化响应，不写业务逻辑。"""
from __future__ import annotations

import asyncio
import logging
from typing import AsyncIterator

from fastapi import APIRouter, Query
from fastapi.responses import PlainTextResponse, StreamingResponse
from langchain_core.tools import BaseTool

from ..agent.manus import ManusAgent
from ..errors import AppError, ValidationError
from .deps import get_love_app, get_rag, get_tool_registry
from .sse import SSE_HEADERS, sse_done, sse_pack

logger = logging.getLogger("app.api.ai")

router = APIRouter(prefix="/ai", tags=["ai"])


def _require_message(message: str) -> None:
    if not message or not message.strip():
        raise ValidationError("message 不能为空")


@router.get("/love_app/chat/sync", response_class=PlainTextResponse)
async def chat_with_love_app_sync(
    message: str = Query(..., description="用户消息"),
    chat_id: str = Query("default", alias="chatId", description="会话 ID"),
) -> str:
    """同步调用 AI 恋爱大师。"""
    _require_message(message)
    return await get_love_app().chat(message, chat_id)


async def _love_stream(message: str, chat_id: str) -> AsyncIterator[str]:
    try:
        async for chunk in get_love_app().chat_stream(message, chat_id):
            yield sse_pack(chunk)
    except asyncio.CancelledError:
        logger.info("客户端已断开, chatId=%s", chat_id)
        raise
    except AppError as exc:
        yield sse_pack(f"错误：{exc.message}")
        return
    finally:
        yield sse_done()


@router.get("/love_app/chat/sse")
async def chat_with_love_app_sse(
    message: str = Query(..., description="用户消息"),
    chat_id: str = Query("default", alias="chatId", description="会话 ID"),
) -> StreamingResponse:
    """SSE 流式调用 AI 恋爱大师。"""
    _require_message(message)
    return StreamingResponse(_love_stream(message, chat_id), media_type="text/event-stream", headers=SSE_HEADERS)


@router.get("/love_app/chat/server_sent_event")
async def chat_with_love_app_sse_event(
    message: str = Query(..., description="用户消息"),
    chat_id: str = Query("default", alias="chatId", description="会话 ID"),
) -> StreamingResponse:
    """与 /sse 等价，保留 Java 版接口名以兼容旧调用方。"""
    return await chat_with_love_app_sse(message, chat_id)


async def _manus_stream(message: str) -> AsyncIterator[str]:
    try:
        agent = ManusAgent(get_tool_registry().all())
        async for step_result in agent.run_stream(message):
            yield sse_pack(step_result)
    except asyncio.CancelledError:
        logger.info("客户端已断开（manus）")
        raise
    except AppError as exc:
        yield sse_pack(f"执行错误：{exc.message}")
        return
    finally:
        yield sse_done()


@router.get("/manus/chat")
async def chat_with_manus(message: str = Query(..., description="用户任务")) -> StreamingResponse:
    """SSE 流式调用超级智能体 YuManus。"""
    _require_message(message)
    return StreamingResponse(_manus_stream(message), media_type="text/event-stream", headers=SSE_HEADERS)


@router.get("/manus/chat/sync", response_class=PlainTextResponse)
async def chat_with_manus_sync(message: str = Query(..., description="用户任务")) -> str:
    """同步调用智能体（对应 Java 的 BaseAgent.run），返回全部步骤结果。"""
    _require_message(message)
    agent = ManusAgent(get_tool_registry().all())
    return await agent.run(message)


# ---------------- 恋爱大师的其余能力（对应 LoveApp 的另外四个方法） ----------------


@router.get("/love_app/chat/rag", response_class=PlainTextResponse)
async def chat_with_love_app_rag(
    message: str = Query(..., description="用户消息"),
    chat_id: str = Query("default", alias="chatId", description="会话 ID"),
    status: str | None = Query(None, description="知识库过滤：单身 / 恋爱 / 已婚"),
) -> str:
    """基于本地知识库问答（查询重写 + 向量检索 + 状态过滤）。"""
    _require_message(message)
    return await get_love_app().chat_with_rag(message, chat_id, status=status)


@router.get("/love_app/chat/report")
async def chat_with_love_app_report(
    message: str = Query(..., description="用户消息"),
    chat_id: str = Query("default", alias="chatId", description="会话 ID"),
) -> dict:
    """结构化输出：返回恋爱报告（JSON）。"""
    _require_message(message)
    report = await get_love_app().chat_with_report(message, chat_id)
    return report.model_dump()


@router.get("/love_app/chat/tools", response_class=PlainTextResponse)
async def chat_with_love_app_tools(
    message: str = Query(..., description="用户消息"),
    chat_id: str = Query("default", alias="chatId", description="会话 ID"),
) -> str:
    """带本地工具调用能力的对话。"""
    _require_message(message)
    return await get_love_app().chat_with_tools(message, chat_id)


@router.get("/love_app/chat/mcp", response_class=PlainTextResponse)
async def chat_with_love_app_mcp(
    message: str = Query(..., description="用户消息"),
    chat_id: str = Query("default", alias="chatId", description="会话 ID"),
) -> str:
    """带 MCP 服务工具的对话（需 MCP_ENABLED=true）。"""
    _require_message(message)
    return await get_love_app().chat_with_mcp(message, chat_id)


@router.get("/rag/search")
async def rag_search(
    query: str = Query(..., description="检索语句"),
    status: str | None = Query(None, description="知识库过滤：单身 / 恋爱 / 已婚"),
    top_k: int = Query(3, alias="topK", ge=1, le=10, description="返回条数"),
) -> dict:
    """调试用：直接查看知识库检索结果，便于调阈值。"""
    documents = await get_rag().search(query, status=status, top_k=top_k)
    return {
        "query": query,
        "status": status,
        "count": len(documents),
        "documents": [
            {"content": doc.page_content[:200], "metadata": doc.metadata} for doc in documents
        ],
    }


@router.get("/tools")
async def list_tools() -> dict:
    """调试用：查看当前注册的工具清单。"""
    tools: list[BaseTool] = get_tool_registry().all()
    return {"count": len(tools), "tools": [{"name": t.name, "description": t.description} for t in tools]}
