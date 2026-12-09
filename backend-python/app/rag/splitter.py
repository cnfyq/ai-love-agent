"""文本切分器（对应 MyTokenTextSplitter）：按中文语义边界切块，保留元信息。"""
from __future__ import annotations

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

_splitter = RecursiveCharacterTextSplitter(
    chunk_size=300,
    chunk_overlap=50,
    separators=["\n\n", "\n", "。", "；", "，", " "],
    keep_separator=True,
)


def split_documents(documents: list[Document]) -> list[Document]:
    return _splitter.split_documents(documents)
