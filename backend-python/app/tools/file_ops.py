"""文件读写工具（对应 FileOperationTool），用 LangChain `@tool` 定义。"""
from __future__ import annotations

import asyncio
import logging
from pathlib import Path

from langchain_core.tools import tool
from pydantic import BaseModel, Field

from ..config import get_settings
from .base import ToolRegistry

logger = logging.getLogger("app.tools.file")


class ReadFileArgs(BaseModel):
    fileName: str = Field(description="Name of a file to read")


class WriteFileArgs(BaseModel):
    fileName: str = Field(description="Name of the file to write")
    content: str = Field(description="Content to write to the file")


def _file_dir() -> Path:
    return get_settings().tmp_dir / "file"


def _safe_name(file_name: str) -> str:
    """只允许文件名，防止 ../ 目录穿越。"""
    name = Path(file_name).name
    if not name:
        raise ValueError("文件名不合法")
    return name


def _read(file_name: str) -> str:
    return (_file_dir() / _safe_name(file_name)).read_text(encoding="utf-8")


def _write(file_name: str, content: str) -> str:
    directory = _file_dir()
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / _safe_name(file_name)
    path.write_text(content, encoding="utf-8")
    return str(path)


@tool("readFile", args_schema=ReadFileArgs)
async def read_file(fileName: str) -> str:  # noqa: N803
    """Read content from a file"""
    try:
        return await asyncio.to_thread(_read, fileName)
    except Exception as exc:
        logger.warning("读取文件失败: %s", exc)
        return f"Error reading file: {exc}"


@tool("writeFile", args_schema=WriteFileArgs)
async def write_file(fileName: str, content: str) -> str:  # noqa: N803
    """Write content to a file"""
    try:
        path = await asyncio.to_thread(_write, fileName, content)
        return f"File written successfully to: {path}"
    except Exception as exc:
        logger.warning("写入文件失败: %s", exc)
        return f"Error writing to file: {exc}"


def register(registry: ToolRegistry) -> None:
    registry.register(read_file)
    registry.register(write_file)
