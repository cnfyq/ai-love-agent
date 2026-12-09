"""ReAct 智能体：用 LangGraph 的 `create_react_agent` 实现（对应 Java 的 ReActAgent/ToolCallAgent）。

Spring AI 版本需要自己维护 messageList、手写 think/act 循环；
LangGraph 版本由 `create_react_agent` 编译成「模型节点 + 工具节点」的状态图，
`stream_mode="updates"` 天然提供每一步的执行过程，可直接转成前端需要的 Step 文本。
"""
from __future__ import annotations

import logging
from typing import AsyncIterator

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from langgraph.prebuilt import create_react_agent

from ..advisors import build_callbacks
from ..config import get_settings
from ..errors import UpstreamError, ValidationError
from ..services.llm import content_to_text, get_chat_model
from ..tools.terminate import TERMINATE_TOOL_NAME

logger = logging.getLogger("app.agent.react")


class LangGraphAgent:
    """LangGraph ReAct 智能体封装：统一流式步骤输出与最终回答。"""

    name = "agent"
    system_prompt = ""
    max_steps = 10

    def __init__(self, tools: list) -> None:
        self._tools = tools
        self._settings = get_settings()
        self.last_answer = ""

    def build(self):
        """编译状态图：模型负责决策，工具节点负责执行。"""
        return create_react_agent(get_chat_model(), self._tools, prompt=self.system_prompt or None)

    async def astream_steps(self, messages: list[BaseMessage]) -> AsyncIterator[str]:
        """逐步输出执行过程，格式与 Java 版一致：`Step N: ...`。"""
        graph = self.build()
        step = 0
        config = {
            "callbacks": build_callbacks(),
            # 每步会消耗两个节点（模型 + 工具），留出余量
            "recursion_limit": max(self.max_steps * 2, 4),
        }
        try:
            async for update in graph.astream({"messages": messages}, stream_mode="updates", config=config):
                for _node, payload in update.items():
                    for message in (payload or {}).get("messages", []):
                        if isinstance(message, ToolMessage):
                            step += 1
                            yield f"Step {step}: 工具 {message.name} 返回的结果：{content_to_text(message.content)}"
                            if message.name == TERMINATE_TOOL_NAME:
                                return
                        elif isinstance(message, AIMessage) and not message.tool_calls:
                            text = content_to_text(message.content).strip()
                            if text:
                                step += 1
                                self.last_answer = text
                                yield f"Step {step}: {text}"
        except Exception as exc:
            logger.exception("%s 执行异常: %s", self.name, exc)
            raise UpstreamError(f"智能体执行失败：{exc}") from exc

        if step >= self.max_steps and not self.last_answer:
            yield f"执行结束：达到最大步骤（{self.max_steps}）"

    async def ainvoke_final(self, messages: list[BaseMessage]) -> str:
        """一次性拿到最终回答（供同步接口使用）。"""
        async for _ in self.astream_steps(messages):
            pass
        return self.last_answer or "未获取到有效回复"

    # ---------- 兼容 Java 版 BaseAgent 的两个方法名 ----------

    async def run_stream(self, user_prompt: str, history: list[BaseMessage] | None = None) -> AsyncIterator[str]:
        """流式执行，逐步 yield 结果文本（同 Java 的 BaseAgent.runStream）。"""
        if not user_prompt or not user_prompt.strip():
            raise ValidationError("不能使用空提示词运行代理")
        async for step in self.astream_steps([*(history or []), HumanMessage(content=user_prompt)]):
            yield step

    async def run(self, user_prompt: str, history: list[BaseMessage] | None = None) -> str:
        """同步执行，返回全部步骤结果拼接（同 Java 的 BaseAgent.run）。"""
        results: list[str] = []
        async for step in self.run_stream(user_prompt, history):
            results.append(step)
        return "\n".join(results)
