"""RAG 服务：LangChain 检索链（Retriever + create_retrieval_chain）。

对应 Java 的：
- `LoveAppVectorStoreConfig`（向量库）
- `LoveAppRagCustomAdvisorFactory`（状态过滤 + 阈值 + topK）
- `LoveAppContextualQueryAugmenterFactory`（空上下文兜底）
- `RetrievalAugmentationAdvisor`（检索增强）

LangChain 的等价写法是 `VectorStoreRetriever` + `create_stuff_documents_chain` +
`create_retrieval_chain`，多查询召回用内置 `MultiQueryRetriever`。
"""
from __future__ import annotations

import asyncio
import logging
from functools import lru_cache

from langchain.chains import create_retrieval_chain
from langchain.chains.combine_documents import create_stuff_documents_chain
from langchain_core.documents import Document
from langchain_core.messages import BaseMessage
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.retrievers import BaseRetriever
from langchain.retrievers.multi_query import MultiQueryRetriever

from ..advisors import build_callbacks
from ..agent.system_prompt import SYSTEM_PROMPT
from ..config import get_settings
from ..errors import ConfigError, UpstreamError
from ..services.llm import get_chat_model, get_embedding_model
from .enricher import enrich_documents
from .loader import DOC_DIR, load_documents
from .query_rewriter import rewrite_query
from .splitter import split_documents
from .vector_store import CosineInMemoryVectorStore

logger = logging.getLogger("app.rag.service")

# 对应 Java 的 LoveAppContextualQueryAugmenterFactory：检索不到内容时的兜底话术
EMPTY_CONTEXT_REPLY = (
    "抱歉，我只能回答恋爱相关的问题，别的没办法帮到您哦，"
    "有问题可以联系编程导航客服 https://codefather.cn"
)


class RagService:
    def __init__(self) -> None:
        self._store: CosineInMemoryVectorStore | None = None
        self._lock = asyncio.Lock()
        self._settings = get_settings()

    # ---------- 索引 ----------

    async def ensure_index(self) -> None:
        """首次调用时构建索引；向量化失败抛 UpstreamError，不污染启动流程。"""
        if self._store is not None:
            return
        async with self._lock:
            if self._store is not None:
                return
            documents = load_documents()
            if not documents:
                raise ConfigError(f"知识库为空，请检查目录 {DOC_DIR}")

            chunks = split_documents(documents)
            if self._settings.rag_keyword_enrich:
                chunks = await enrich_documents(chunks)
            logger.info("开始向量化: %d 个片段", len(chunks))
            try:
                store = CosineInMemoryVectorStore(embedding=get_embedding_model())
                await store.aadd_documents(chunks)
            except Exception as exc:
                logger.error("向量化失败: %s", exc)
                raise UpstreamError("知识库向量化失败，请检查向量模型配置") from exc
            self._store = store
            logger.info("向量库就绪: %d 个片段", len(chunks))

    # ---------- 检索器 ----------

    def _retriever(self, status: str | None = None, top_k: int | None = None, multi_query: bool = False) -> BaseRetriever:
        assert self._store is not None
        search_kwargs: dict = {
            "k": top_k or self._settings.rag_top_k,
            "score_threshold": self._settings.rag_similarity_threshold,
        }
        if status:
            # VectorStoreRetriever 支持传入过滤函数（等价于 Java 的 FilterExpression）
            search_kwargs["filter"] = lambda doc: doc.metadata.get("status") == status

        retriever: BaseRetriever = self._store.as_retriever(
            search_type="similarity_score_threshold", search_kwargs=search_kwargs
        )
        if multi_query:
            # LangChain 内置的多查询召回：LLM 生成多个变体查询后合并去重
            retriever = MultiQueryRetriever.from_llm(retriever=retriever, llm=get_chat_model())
        return retriever

    async def search(self, query: str, status: str | None = None, top_k: int | None = None) -> list[Document]:
        """调试用：直接返回检索到的文档。"""
        if not self._settings.rag_enabled:
            raise ConfigError("RAG 已关闭（RAG_ENABLED=false）")
        await self.ensure_index()
        retriever = self._retriever(status=status, top_k=top_k, multi_query=self._settings.rag_multi_query)
        try:
            documents = await retriever.ainvoke(query)
        except Exception as exc:
            logger.error("检索失败: %s", exc)
            raise UpstreamError("知识库检索失败，请稍后重试") from exc
        logger.info("检索 '%s' → 命中 %d 条（阈值 %.2f）", query[:40], len(documents),
                    self._settings.rag_similarity_threshold)
        return documents

    # ---------- 问答链 ----------

    def _qa_chain(self, retriever: BaseRetriever):
        prompt = ChatPromptTemplate.from_messages(
            [
                ("system", SYSTEM_PROMPT),
                MessagesPlaceholder("history", optional=True),
                (
                    "human",
                    "请仅依据下面的参考资料回答用户问题；参考资料不足时，如实说明不知道，不要编造。\n\n"
                    "参考资料：\n{context}\n\n用户问题：{input}",
                ),
            ]
        )
        combine_docs_chain = create_stuff_documents_chain(get_chat_model(), prompt)
        return create_retrieval_chain(retriever, combine_docs_chain)

    async def answer(
        self,
        question: str,
        history: list[BaseMessage] | None = None,
        status: str | None = None,
    ) -> tuple[str, list[Document]]:
        """返回 (回答, 命中的文档)；没有命中时返回兜底话术和空列表。"""
        if not self._settings.rag_enabled:
            raise ConfigError("RAG 已关闭（RAG_ENABLED=false）")
        await self.ensure_index()

        retriever = self._retriever(status=status, multi_query=self._settings.rag_multi_query)
        chain = self._qa_chain(retriever)
        rewritten = await rewrite_query(question)
        try:
            result = await chain.ainvoke(
                {"input": rewritten, "question": question, "history": history or []},
                config={"callbacks": build_callbacks()},
            )
        except ConfigError:
            raise
        except Exception as exc:
            logger.error("RAG 问答失败: %s", exc)
            raise UpstreamError("知识库问答失败，请稍后重试") from exc

        documents: list[Document] = result.get("context", []) or []
        if not documents:
            return EMPTY_CONTEXT_REPLY, []
        return str(result.get("answer", "")).strip(), documents


@lru_cache(maxsize=1)
def get_rag_service() -> RagService:
    return RagService()
