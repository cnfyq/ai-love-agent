"""模型层：ChatOpenAI / Embeddings 单例 + 消息工具。

`MODEL_PROVIDER=dashscope` 走百炼兼容模式；`MODEL_PROVIDER=ollama` 走本地 Ollama 的 OpenAI 兼容端点。
"""
from functools import lru_cache

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_openai import ChatOpenAI, OpenAIEmbeddings

from ..config import get_settings


@lru_cache(maxsize=1)
def get_chat_model() -> ChatOpenAI:
    """对话模型单例，换模型只改 .env。"""
    settings = get_settings()
    if settings.is_ollama:
        return ChatOpenAI(
            model=settings.ollama_model,
            api_key="ollama",
            base_url=settings.ollama_base_url,
            temperature=0.7,
            timeout=settings.request_timeout,
            max_retries=2,
        )
    return ChatOpenAI(
        model=settings.model_name,
        api_key=settings.dashscope_api_key,
        base_url=settings.dashscope_base_url,
        temperature=0.7,
        timeout=settings.request_timeout,
        max_retries=2,
    )


@lru_cache(maxsize=1)
def get_embedding_model() -> OpenAIEmbeddings:
    """向量模型单例。check_embedding_ctx_length=False：第三方兼容端点不吃 OpenAI 的 token 数组。"""
    settings = get_settings()
    if settings.is_ollama:
        return OpenAIEmbeddings(
            model=settings.ollama_embedding_model,
            api_key="ollama",
            base_url=settings.ollama_base_url,
            check_embedding_ctx_length=False,
        )
    return OpenAIEmbeddings(
        model=settings.embedding_model,
        api_key=settings.dashscope_api_key,
        base_url=settings.dashscope_base_url,
        dimensions=settings.embedding_dimensions,
        check_embedding_ctx_length=False,
        timeout=settings.request_timeout,
        max_retries=2,
    )


def to_messages(history: list[dict]) -> list[BaseMessage]:
    """把会话记忆（role/content 字典）转成 LangChain 消息对象。"""
    messages: list[BaseMessage] = []
    for item in history:
        if item["role"] == "user":
            messages.append(HumanMessage(content=item["content"]))
        else:
            messages.append(AIMessage(content=item["content"]))
    return messages


def content_to_text(content) -> str:
    """兼容三种返回：字符串、内容块列表、None。"""
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and block.get("type") == "text":
                parts.append(str(block.get("text", "")))
        return "".join(parts)
    return str(content)
