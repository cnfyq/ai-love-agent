"""Re2 复读 Advisor（对应 ReReadingAdvisor）：把用户问题再说一遍，提升推理表现。

LangChain 写法是一个 `RunnableLambda`，直接串进 LCEL 链里，位置相当于 Spring AI 的 before()。
"""
from __future__ import annotations

from langchain_core.runnables import Runnable, RunnableLambda

TEMPLATE = "{query}\nRead the question again: {query}"


def _re_read(payload: dict) -> dict:
    text = payload.get("input")
    if not isinstance(text, str) or not text.strip():
        return payload
    return {**payload, "input": TEMPLATE.format(query=text)}


def re_read_runnable() -> Runnable:
    return RunnableLambda(_re_read)
