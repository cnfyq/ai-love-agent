"""AI 恋爱大师：LangChain LCEL 链 + RunnableWithMessageHistory + LangGraph 智能体。

对应 Java 的 LoveApp，但改成 LangChain 原生写法：
- 提示词编排：`ChatPromptTemplate` + `MessagesPlaceholder`
- 会话记忆：`RunnableWithMessageHistory` + `BaseChatMessageHistory`
- 流式输出：`chain.astream()`
- 结构化输出：`with_structured_output`
- 工具对话：LangGraph `create_react_agent`
"""
from __future__ import annotations

import json
import logging
from typing import AsyncIterator

from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.runnables import Runnable
from langchain_core.runnables.history import RunnableWithMessageHistory

from ..advisors import build_callbacks
from ..advisors.re_reading import re_read_runnable
from ..agent.system_prompt import REPORT_PROMPT, SYSTEM_PROMPT
from ..config import get_settings
from ..errors import ConfigError, UpstreamError, ValidationError
from ..models.love_report import LoveReport
from ..rag.service import RagService
from .llm import get_chat_model
from .memory import ChatHistoryStore
from .registry import get_tool_registry

logger = logging.getLogger("app.love_app")

__all__ = ["LoveAppService", "SYSTEM_PROMPT"]


class LoveAppService:
    def __init__(self, history_store: ChatHistoryStore, rag: RagService):
        self._history = history_store
        self._rag = rag
        self._settings = get_settings()

    # ---------- 链的组装 ----------

    def _prompt(self) -> ChatPromptTemplate:
        return ChatPromptTemplate.from_messages(
            [
                ("system", SYSTEM_PROMPT),
                MessagesPlaceholder("history"),
                ("human", "{input}"),
            ]
        )

    def _base_chain(self) -> Runnable:
        chain: Runnable = self._prompt() | get_chat_model() | StrOutputParser()
        if self._settings.re_reading_advisor:
            # Re2 复读：RunnableLambda 串进链条，等价于 Spring AI 的 ReReadingAdvisor
            chain = re_read_runnable() | chain
        return chain

    def _chat_chain(self) -> RunnableWithMessageHistory:
        return RunnableWithMessageHistory(
            self._base_chain(),
            self._history.get,
            input_messages_key="input",
            history_messages_key="history",
        )

    def _config(self, chat_id: str) -> dict:
        return {"configurable": {"session_id": chat_id}, "callbacks": build_callbacks()}

    def _remember(self, chat_id: str, reply: str) -> None:
        self._history.get(chat_id).add_messages([AIMessage(content=reply)])

    # ---------- 基础对话 ----------

    async def chat(self, message: str, chat_id: str) -> str:
        """同步（非流式）回答，对应 /ai/love_app/chat/sync。"""
        if not message or not message.strip():
            raise ValidationError("message 不能为空")
        try:
            content = await self._chat_chain().ainvoke({"input": message}, config=self._config(chat_id))
        except Exception as exc:
            logger.error("同步对话失败: %s", exc)
            raise UpstreamError("大模型调用失败，请稍后重试") from exc
        logger.info("同步回答完成, 长度=%d", len(content))
        return content.strip()

    async def chat_stream(self, message: str, chat_id: str) -> AsyncIterator[str]:
        """流式回答，逐块 yield 文本增量，对应 /ai/love_app/chat/sse。"""
        if not message or not message.strip():
            raise ValidationError("message 不能为空")
        try:
            async for chunk in self._chat_chain().astream({"input": message}, config=self._config(chat_id)):
                if chunk:
                    yield chunk
        except Exception as exc:
            logger.error("流式对话失败: %s", exc)
            raise UpstreamError("大模型调用失败，请稍后重试") from exc

    # ---------- 结构化输出 ----------

    async def chat_with_report(self, message: str, chat_id: str) -> LoveReport:
        """生成结构化恋爱报告，对应 LoveApp.doChatWithReport。"""
        if not message or not message.strip():
            raise ValidationError("message 不能为空")

        prompt = ChatPromptTemplate.from_messages(
            [
                ("system", REPORT_PROMPT),
                MessagesPlaceholder("history"),
                ("human", "{input}"),
            ]
        )
        chain = prompt | get_chat_model().with_structured_output(LoveReport, method="function_calling")
        history = self._history.get(chat_id)
        try:
            report = await chain.ainvoke(
                {"input": message, "history": history.messages},
                config={"callbacks": build_callbacks()},
            )
        except Exception as exc:
            logger.error("生成恋爱报告失败: %s", exc)
            raise UpstreamError("大模型调用失败，请稍后重试") from exc

        assert isinstance(report, LoveReport)
        history.add_messages(
            [HumanMessage(content=message), AIMessage(content=json.dumps(report.model_dump(), ensure_ascii=False))]
        )
        logger.info("报告生成完成: %s（%d 条建议）", report.title, len(report.suggestions))
        return report

    # ---------- RAG 知识库问答 ----------

    async def chat_with_rag(self, message: str, chat_id: str, status: str | None = None) -> str:
        """检索增强问答，对应 LoveApp.doChatWithRag（查询重写 + 检索链）。"""
        if not message or not message.strip():
            raise ValidationError("message 不能为空")

        history = self._history.get(chat_id)
        try:
            answer, documents = await self._rag.answer(message, history.messages, status=status)
        except (ConfigError, UpstreamError):
            raise
        except Exception as exc:
            logger.error("知识库问答失败: %s", exc)
            raise UpstreamError("知识库问答失败，请稍后重试") from exc

        history.add_messages([HumanMessage(content=message), AIMessage(content=answer)])
        logger.info("知识库问答完成, 引用 %d 条资料", len(documents))
        return answer

    # ---------- 工具调用 ----------

    async def chat_with_tools(self, message: str, chat_id: str) -> str:
        """带本地工具的对话，对应 LoveApp.doChatWithTools。"""
        from ..agent.love_tool_agent import LoveToolAgent

        return await self._run_agent(LoveToolAgent(get_tool_registry()), message, chat_id)

    async def chat_with_mcp(self, message: str, chat_id: str) -> str:
        """带 MCP 工具的对话，对应 LoveApp.doChatWithMcp。"""
        from ..agent.love_tool_agent import LoveToolAgent
        from ..mcp import get_mcp_tools

        tools = await get_mcp_tools()
        if not tools:
            raise ConfigError("MCP 未启用或没有可用工具，请检查 MCP_ENABLED 与 mcp-servers.json")
        return await self._run_agent(LoveToolAgent([], extra_tools=tools), message, chat_id)

    async def _run_agent(self, agent, message: str, chat_id: str) -> str:
        if not message or not message.strip():
            raise ValidationError("message 不能为空")
        history = self._history.get(chat_id)
        try:
            answer = await agent.run_to_final(message, history=history.messages)
        except Exception as exc:
            logger.error("智能体对话失败: %s", exc)
            raise UpstreamError("智能体执行失败，请稍后重试") from exc
        history.add_messages([HumanMessage(content=message), AIMessage(content=answer)])
        return answer
