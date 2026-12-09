"""工具注册入口（对应 ToolRegistration）：装配 LangChain `@tool` 定义的工具。"""
from __future__ import annotations

from . import file_ops, pdf, terminate, terminal, web
from .base import ToolRegistry

__all__ = ["ToolRegistry", "build_registry"]

_REGISTER_FUNCS = (file_ops.register, web.register, terminal.register, pdf.register, terminate.register)


def build_registry() -> ToolRegistry:
    registry = ToolRegistry()
    for register in _REGISTER_FUNCS:
        register(registry)
    return registry
