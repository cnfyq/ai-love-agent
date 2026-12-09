"""查询重写（对应 QueryRewriter）：Prompt | LLM | StrOutputParser 的 LCEL 小链。"""
from __future__ import annotations

import logging
from functools import lru_cache

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import Runnable

from ..services.llm import get_chat_model

logger = logging.getLogger("app.rag.rewriter")

_SYSTEM = (
    "你是一名检索查询改写器。请把用户的口语化问题改写为语义明确、信息完整、"
    "适合在恋爱问答知识库中做相似度检索的查询语句。"
    "只输出改写后的查询，不要解释、不要加引号。"
)


@lru_cache(maxsize=1)
def _chain() -> Runnable:
    prompt = ChatPromptTemplate.from_messages([("system", _SYSTEM), ("human", "{query}")])
    return prompt | get_chat_model() | StrOutputParser()


async def rewrite_query(message: str) -> str:
    """改写失败时回退为原问题，保证链路可用。"""
    if not message or not message.strip():
        return message
    try:
        rewritten = (await _chain().ainvoke({"query": message})).strip().strip("“”\"'")
        return rewritten or message
    except Exception as exc:
        logger.warning("查询重写失败，回退原问题: %s", exc)
        return message
