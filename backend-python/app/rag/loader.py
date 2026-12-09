"""文档加载器（对应 LoveAppDocumentLoader）：读 resources/document/*.md，按问答切段。"""
from __future__ import annotations

import logging
import re

from langchain_core.documents import Document

from ..config import BASE_DIR

logger = logging.getLogger("app.rag.loader")

DOC_DIR = BASE_DIR / "resources" / "document"
# 优先匹配「- 单身篇」这种结尾标记，避免把标题开头的「恋爱常见问题」误当状态
_STATUS_SEGMENT = re.compile(r"-\s*(单身|恋爱|已婚)\s*篇")
_STATUS = re.compile(r"(单身|恋爱|已婚)")
_QUESTION = re.compile(r"^#{3,4}\s*(.+)$", re.MULTILINE)


def _status_of(filename: str) -> str:
    matched = _STATUS_SEGMENT.search(filename)
    if matched:
        return matched.group(1)
    fallback = _STATUS.search(filename.rsplit("-", 1)[-1])
    return fallback.group(1) if fallback else "未知"


def _split_by_question(text: str) -> list[tuple[str, str]]:
    """按 `###/#### 问题` 分段，返回 [(问题, 正文)]。"""
    marks = list(_QUESTION.finditer(text))
    if not marks:
        return [("", text.strip())] if text.strip() else []

    sections: list[tuple[str, str]] = []
    head = text[: marks[0].start()].strip()
    if head and not head.startswith("# "):
        head = ""
    for index, mark in enumerate(marks):
        end = marks[index + 1].start() if index + 1 < len(marks) else len(text)
        body = text[mark.end() : end].strip()
        if body:
            sections.append((mark.group(1).strip(), body))
    return sections


def load_documents() -> list[Document]:
    """加载全部 Markdown 文档，元信息里带上 filename / status / question。"""
    if not DOC_DIR.exists():
        logger.warning("知识库目录不存在: %s", DOC_DIR)
        return []

    documents: list[Document] = []
    for path in sorted(DOC_DIR.glob("*.md")):
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            logger.error("读取文档失败 %s: %s", path.name, exc)
            continue

        status = _status_of(path.name)
        for index, (question, body) in enumerate(_split_by_question(text)):
            content = f"{question}\n{body}".strip() if question else body
            documents.append(
                Document(
                    page_content=content,
                    metadata={
                        "filename": path.name,
                        "status": status,
                        "question": question,
                        "source": f"{path.name}#{index}",
                    },
                )
            )
    logger.info("知识库加载完成: %d 个问答片段", len(documents))
    return documents
