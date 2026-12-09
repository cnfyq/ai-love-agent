"""关键词元信息增强（对应 MyKeywordEnricher）：让模型为每个片段提取关键词。"""
from __future__ import annotations

import logging

from langchain_core.documents import Document
from langchain_core.messages import HumanMessage, SystemMessage

from ..services.llm import content_to_text, get_chat_model

logger = logging.getLogger("app.rag.enricher")

_PROMPT = (
    "请从下面的文本中提取 5 个最能概括主题的关键词，用英文逗号分隔。"
    "只输出关键词，不要序号、不要解释。"
)


async def enrich_documents(documents: list[Document]) -> list[Document]:
    """为每个片段补充 excerpt_keywords 元信息；单条失败不影响整体。"""
    if not documents:
        return documents

    model = get_chat_model()
    enriched: list[Document] = []
    for index, doc in enumerate(documents, start=1):
        try:
            result = await model.ainvoke(
                [SystemMessage(content=_PROMPT), HumanMessage(content=doc.page_content[:800])]
            )
            keywords = content_to_text(result.content).strip().strip("，,")
        except Exception as exc:
            logger.warning("关键词提取失败（第 %d 条）: %s", index, exc)
            keywords = ""

        metadata = dict(doc.metadata)
        if keywords:
            metadata["excerpt_keywords"] = keywords
        enriched.append(Document(page_content=doc.page_content, metadata=metadata))

    logger.info("关键词增强完成: %d 条", len(enriched))
    return enriched
