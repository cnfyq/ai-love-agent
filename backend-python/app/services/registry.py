"""工具注册表单例（独立成模块，避免 api.deps 与 services.love_app 循环导入）。"""
from functools import lru_cache

from ..tools import ToolRegistry, build_registry


@lru_cache(maxsize=1)
def get_tool_registry() -> ToolRegistry:
    return build_registry()
