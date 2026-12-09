"""恋爱大师工具智能体：恋爱专家人设 + 工具，对应 LoveApp.doChatWithTools / doChatWithMcp。"""
from __future__ import annotations

from langchain_core.messages import BaseMessage

from ..config import get_settings
from ..tools import ToolRegistry
from .react import LangGraphAgent
from .system_prompt import LOVE_TOOL_PROMPT

TOOL_HINT = (
    "\n\n在回答前，如果问题涉及外部信息（联网搜索、网页内容、文件读写、生成 PDF、下载资源），"
    "请优先调用合适的工具获取真实数据，再结合结果给出建议。"
)


class LoveToolAgent(LangGraphAgent):
    name = "loveToolAgent"

    def __init__(self, tools: ToolRegistry | list, extra_tools: list | None = None) -> None:
        tool_list = tools.all() if isinstance(tools, ToolRegistry) else tools
        super().__init__([*tool_list, *(extra_tools or [])])
        self.system_prompt = LOVE_TOOL_PROMPT + TOOL_HINT
        self.max_steps = min(get_settings().agent_max_steps, 8)  # 恋爱对话不需要太多轮

    async def run_to_final(self, message: BaseMessage | str, history: list[BaseMessage] | None = None) -> str:
        from langchain_core.messages import HumanMessage

        prompt = HumanMessage(content=message) if isinstance(message, str) else message
        return await self.ainvoke_final([*(history or []), prompt])
