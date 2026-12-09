"""会话记忆：基于 LangChain 的 `BaseChatMessageHistory` 抽象。

- 内存版：窗口裁剪，对应 Java 的 `MessageWindowChatMemory`
- 文件版：JSON 落盘，对应 `FileBasedChatMemory`

窗口裁剪在 `add_messages` 里完成，语义与 Java 的 `maxMessages` 一致。
"""
from __future__ import annotations

import json
import logging
import os
import re
from pathlib import Path

from langchain_core.chat_history import BaseChatMessageHistory
from langchain_core.messages import BaseMessage, messages_from_dict, messages_to_dict

logger = logging.getLogger("app.memory")

_SAFE_ID = re.compile(r"[^A-Za-z0-9_\-]")


class WindowChatMessageHistory(BaseChatMessageHistory):
    """内存中的窗口记忆。"""

    def __init__(self, max_messages: int = 20):
        self._max = max_messages
        self._messages: list[BaseMessage] = []

    @property
    def messages(self) -> list[BaseMessage]:  # type: ignore[override]
        return self._messages

    def add_messages(self, messages: list[BaseMessage]) -> None:
        self._messages.extend(messages)
        overflow = len(self._messages) - self._max
        if overflow > 0:
            self._messages = self._messages[overflow:]

    def clear(self) -> None:
        self._messages = []


class JsonChatMessageHistory(WindowChatMessageHistory):
    """文件持久化的窗口记忆，一个会话一个 JSON 文件。"""

    def __init__(self, session_id: str, directory: Path, max_messages: int = 20):
        super().__init__(max_messages)
        self._path = directory / f"{_SAFE_ID.sub('_', session_id) or 'default'}.json"
        self._load()

    def _load(self) -> None:
        if not self._path.exists():
            return
        try:
            payload = json.loads(self._path.read_text(encoding="utf-8"))
            self._messages = messages_from_dict(payload.get("messages", []))
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            logger.warning("读取会话记忆失败 %s: %s", self._path.name, exc)

    def _persist(self) -> None:
        tmp = self._path.with_suffix(".tmp")
        try:
            payload = {"messages": messages_to_dict(self._messages)}
            tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(tmp, self._path)  # 原子替换，避免半截文件
        except OSError as exc:
            logger.warning("写入会话记忆失败 %s: %s", self._path.name, exc)

    def add_messages(self, messages: list[BaseMessage]) -> None:
        super().add_messages(messages)
        self._persist()

    def clear(self) -> None:
        super().clear()
        if self._path.exists():
            self._path.unlink(missing_ok=True)


class ChatHistoryStore:
    """按 session_id 提供历史对象，可直接传给 `RunnableWithMessageHistory`。"""

    def __init__(self, max_messages: int = 20, directory: Path | None = None):
        self._max = max_messages
        self._directory = directory
        self._cache: dict[str, BaseChatMessageHistory] = {}
        if directory is not None:
            directory.mkdir(parents=True, exist_ok=True)

    def get(self, session_id: str) -> BaseChatMessageHistory:
        history = self._cache.get(session_id)
        if history is None:
            if self._directory is None:
                history = WindowChatMessageHistory(self._max)
            else:
                history = JsonChatMessageHistory(session_id, self._directory, self._max)
            self._cache[session_id] = history
        return history

    def clear(self, session_id: str) -> None:
        self._cache.pop(session_id, None)
        if self._directory is not None:
            path = self._directory / f"{_SAFE_ID.sub('_', session_id) or 'default'}.json"
            if path.exists():
                path.unlink(missing_ok=True)
        logger.info("已清理会话记忆: %s", session_id)
