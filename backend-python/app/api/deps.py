"""依赖装配：服务与工具的全局单例，供控制器注入使用。"""
from __future__ import annotations

from functools import lru_cache

from ..config import get_settings
from ..rag.service import RagService, get_rag_service
from ..services.love_app import LoveAppService
from ..services.memory import ChatHistoryStore
from ..services.registry import get_tool_registry
from ..tools import ToolRegistry

__all__ = ["get_history_store", "get_love_app", "get_tool_registry", "get_rag", "ToolRegistry", "RagService"]


@lru_cache(maxsize=1)
def get_history_store() -> ChatHistoryStore:
    """按 MEMORY_BACKEND 决定内存记忆还是文件持久化记忆。"""
    settings = get_settings()
    directory = settings.memory_path if settings.memory_backend == "file" else None
    return ChatHistoryStore(max_messages=settings.memory_max_messages, directory=directory)


@lru_cache(maxsize=1)
def get_love_app() -> LoveAppService:
    return LoveAppService(history_store=get_history_store(), rag=get_rag_service())


def get_rag() -> RagService:
    return get_rag_service()
