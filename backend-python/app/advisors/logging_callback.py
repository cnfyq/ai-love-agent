"""自定义日志 Advisor（对应 MyLoggerAdvisor）：打印每次请求的消息与模型回复文本。

Spring AI 用 CallAdvisor/StreamAdvisor 拦截调用；LangChain 的对应物是 CallbackHandler。
"""
from __future__ import annotations

import logging
from typing import Any

from langchain_core.callbacks import BaseCallbackHandler

from ..config import get_settings
from ..services.llm import content_to_text

logger = logging.getLogger("app.advisor.logging")

_MAX_CHARS = 800


def _truncate(value: Any, limit: int = _MAX_CHARS) -> str:
    text = content_to_text(value) if not isinstance(value, str) else value
    text = text.replace("\n", " ").strip()
    return text if len(text) <= limit else text[:limit] + "…"


class AiLoggingCallback(BaseCallbackHandler):
    """只输出单次用户提示词和 AI 回复文本，info 级别。"""

    def __init__(self) -> None:
        self._tokens: list[str] = []

    def on_chat_model_start(self, serialized, messages, **kwargs) -> None:  # noqa: ANN001
        self._tokens = []
        try:
            for batch in messages:
                for message in batch:
                    logger.info("AI Request [%s]: %s", message.type, _truncate(message.content))
        except Exception:  # 日志失败绝不影响主流程
            logger.debug("记录请求日志失败", exc_info=True)

    def on_llm_new_token(self, token: str, **kwargs) -> None:  # noqa: ANN003
        self._tokens.append(token)

    def on_llm_end(self, response, **kwargs) -> None:  # noqa: ANN001
        try:
            if self._tokens:
                text = "".join(self._tokens)
            else:
                generation = response.generations[0][0]
                text = content_to_text(getattr(generation, "text", "") or getattr(generation, "message", ""))
            logger.info("AI Response: %s", _truncate(text))
        except Exception:
            logger.debug("记录响应日志失败", exc_info=True)
        finally:
            self._tokens = []

    def on_llm_error(self, error: BaseException, **kwargs) -> None:  # noqa: ANN003
        logger.warning("AI 调用失败: %s", error)


def build_callbacks() -> list:
    """按配置装配回调；关闭时返回空列表。"""
    return [AiLoggingCallback()] if get_settings().logging_advisor else []
