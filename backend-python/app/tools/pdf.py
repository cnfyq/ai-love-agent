"""PDF 生成工具（对应 PDFGenerationTool），用 LangChain `@tool` 定义。"""
from __future__ import annotations

import asyncio
import logging
from pathlib import Path

from langchain_core.tools import tool
from pydantic import BaseModel, Field
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from ..config import get_settings
from .base import ToolRegistry

logger = logging.getLogger("app.tools.pdf")

_FONT = "STSong-Light"
_font_ready = False


class GeneratePdfArgs(BaseModel):
    fileName: str = Field(description="Name of the file to save the generated PDF")
    content: str = Field(description="Content to be included in the PDF")


def _ensure_font() -> None:
    global _font_ready
    if not _font_ready:
        pdfmetrics.registerFont(UnicodeCIDFont(_FONT))
        _font_ready = True


def _generate(file_name: str, content: str) -> str:
    directory = get_settings().tmp_dir / "pdf"
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / Path(file_name).name

    _ensure_font()
    style = ParagraphStyle(name="body", fontName=_FONT, fontSize=11, leading=18, wordWrap="CJK")
    doc = SimpleDocTemplate(str(path), pagesize=A4, title=path.stem)
    story = []
    for block in content.split("\n"):
        escaped = block.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        story.append(Paragraph(escaped or " ", style))
        story.append(Spacer(1, 6))
    doc.build(story)
    return str(path)


@tool("generatePDF", args_schema=GeneratePdfArgs)
async def generate_pdf(fileName: str, content: str) -> str:  # noqa: N803
    """Generate a PDF file with given content"""
    try:
        path = await asyncio.to_thread(_generate, fileName, content)
        return f"PDF generated successfully to: {path}"
    except Exception as exc:
        logger.warning("生成 PDF 失败: %s", exc)
        return f"Error generating PDF: {exc}"


def register(registry: ToolRegistry) -> None:
    registry.register(generate_pdf)
