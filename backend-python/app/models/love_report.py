"""结构化输出模型（对应 Java 的 LoveApp.LoveReport）。"""
from pydantic import BaseModel, Field


class LoveReport(BaseModel):
    """恋爱报告：标题 + 建议列表。"""

    title: str = Field(description="恋爱报告标题，格式为「{用户名}的恋爱报告」，用户名未知时用「你」")
    suggestions: list[str] = Field(description="针对用户问题的具体建议列表，3-5 条")
