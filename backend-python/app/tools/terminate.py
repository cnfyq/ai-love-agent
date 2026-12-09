"""终止工具（对应 TerminateTool），让自主规划智能体能合理退出。"""
from __future__ import annotations

from langchain_core.tools import tool
from pydantic import BaseModel

from .base import ToolRegistry

TERMINATE_TOOL_NAME = "doTerminate"


class TerminateArgs(BaseModel):
    """无需参数。"""


@tool(TERMINATE_TOOL_NAME, args_schema=TerminateArgs)
async def do_terminate() -> str:
    """Terminate the interaction when the request is met OR if the assistant cannot proceed further with the task.
    When you have finished all the tasks, call this tool to end the work.
    """
    return "任务结束"


def register(registry: ToolRegistry) -> None:
    registry.register(do_terminate)
