"""本地 Ollama 调用（对应 OllamaAiInvoke）：需先 `ollama serve` 并拉取模型。

用法：MODEL_PROVIDER=ollama uv run python -m app.demo.invoke_ollama
"""
from __future__ import annotations

from langchain_core.messages import HumanMessage

from ..services.llm import content_to_text, get_chat_model


def main() -> None:
    model = get_chat_model()
    print(f"当前模型: {model.model_name}")
    answer = model.invoke([HumanMessage(content="你好，我是鱼皮")])
    print(content_to_text(answer.content))


if __name__ == "__main__":
    main()
