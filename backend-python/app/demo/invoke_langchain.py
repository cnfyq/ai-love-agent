"""LangChain 调用（对应 LangChainAiInvoke）：Java 用 LangChain4j，Python 用 langchain-openai。"""
from __future__ import annotations

from langchain_core.messages import HumanMessage

from ..services.llm import content_to_text, get_chat_model


def main() -> None:
    answer = get_chat_model().invoke([HumanMessage(content="用一句话介绍 LangChain")])
    print(content_to_text(answer.content))


if __name__ == "__main__":
    main()
