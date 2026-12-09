"""多查询扩展（对应 MultiQueryExpanderDemo）。

生产链路里用 LangChain 内置的 `MultiQueryRetriever`（见 rag/service.py），
这里保留一个「只看扩展结果」的演示链，方便观察模型生成了哪些变体查询。
"""
from __future__ import annotations

import logging
from functools import lru_cache

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import Runnable

from ..services.llm import get_chat_model

logger = logging.getLogger("app.rag.multi_query")

_SYSTEM = (
    "你是一名检索查询扩展器。请把用户问题改写成 {count} 个语义相近但角度不同的查询，"
    "每行一个，不要序号、不要解释。"
)


@lru_cache(maxsize=1)
def _chain() -> Runnable:
    prompt = ChatPromptTemplate.from_messages([("system", _SYSTEM), ("human", "{query}")])
    return prompt | get_chat_model() | StrOutputParser()


async def expand_queries(query: str, count: int = 3) -> list[str]:
    """返回包含原问题在内的查询列表；失败时只返回原问题。"""
    try:
        text = await _chain().ainvoke({"query": query, "count": count})
        variants = [line.strip(" -•\t") for line in text.splitlines() if line.strip()]
        return list(dict.fromkeys([query, *variants[:count]]))
    except Exception as exc:
        logger.warning("多查询扩展失败，回退原问题: %s", exc)
        return [query]
