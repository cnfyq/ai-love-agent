"""YuManus：拥有自主规划能力的超级智能体（对应 YuManus）。

只保留「人设 + 步数上限」，ReAct 循环交给 LangGraph 的 create_react_agent。
"""
from __future__ import annotations

from typing import AsyncIterator

from ..config import get_settings
from ..tools import ToolRegistry
from .react import LangGraphAgent

SYSTEM_PROMPT = (
    "You are YuManus, an all-capable AI assistant, aimed at solving any task presented by the user.\n"
    "You have various tools at your disposal that you can call upon to efficiently complete complex requests.\n"
    "For complex tasks, you can break down the problem and use different tools step by step to solve it.\n"
    "After using each tool, clearly explain the execution results and suggest the next steps.\n"
    "If you want to stop the interaction at any point, use the `doTerminate` tool/function call.\n"
)


class ManusAgent(LangGraphAgent):
    name = "yuManus"
    system_prompt = SYSTEM_PROMPT

    def __init__(self, tools: ToolRegistry | list) -> None:
        tool_list = tools.all() if isinstance(tools, ToolRegistry) else tools
        super().__init__(tool_list)
        self.max_steps = get_settings().agent_max_steps
