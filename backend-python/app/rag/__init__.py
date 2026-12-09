"""RAG 模块：文档加载 → 切分 → 关键词增强 → 向量检索。

对应 Java 的 rag 包：LoveAppDocumentLoader / MyTokenTextSplitter / MyKeywordEnricher /
LoveAppVectorStoreConfig / LoveAppRagCustomAdvisorFactory / QueryRewriter。
"""
from .loader import DOC_DIR, load_documents
from .service import EMPTY_CONTEXT_REPLY, RagService, get_rag_service

__all__ = ["DOC_DIR", "load_documents", "EMPTY_CONTEXT_REPLY", "RagService", "get_rag_service"]
