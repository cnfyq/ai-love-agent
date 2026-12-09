"""工具基座：统一使用 LangChain 的 `@tool`（StructuredTool）定义，不再手写 JSON Schema。

对应 Spring AI 的 `@Tool` / `@ToolParam`，LangChain 的等价物是 `@tool` + pydantic `args_schema`。
"""
from __future__ import annotations

from dataclasses import dataclass, field

from langchain_core.tools import BaseTool


@dataclass
class ToolRegistry:
    """工具注册表：按名字索引 LangChain BaseTool。"""

    _tools: dict[str, BaseTool] = field(default_factory=dict)

    def register(self, tool: BaseTool) -> None:
        self._tools[tool.name] = tool

    def all(self) -> list[BaseTool]:
        return list(self._tools.values())

    def get(self, name: str) -> BaseTool | None:
        return self._tools.get(name)

    def names(self) -> list[str]:
        return list(self._tools)

    def __len__(self) -> int:
        return len(self._tools)
