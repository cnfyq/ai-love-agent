"""内存向量库：为 `InMemoryVectorStore` 补上 relevance score 映射。

langchain-core 的 `InMemoryVectorStore` 本身没实现 `_select_relevance_score_fn`，
导致 `as_retriever(search_type="similarity_score_threshold")` 会抛 NotImplementedError。
它的 `similarity_search_with_score` 返回的本来就是余弦相似度（越大越相关），
所以这里直接把相似度当作 relevance score，就能用上 LangChain 的阈值检索。
"""
from __future__ import annotations

from typing import Callable

from langchain_core.vectorstores import InMemoryVectorStore


class CosineInMemoryVectorStore(InMemoryVectorStore):
    def _select_relevance_score_fn(self) -> Callable[[float], float]:
        return lambda score: score
