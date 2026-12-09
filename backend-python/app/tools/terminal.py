"""终端命令执行工具（对应 TerminalOperationTool），用 LangChain `@tool` 定义。

默认关闭，需显式开启，且限制工作目录与超时。
"""
from __future__ import annotations

import asyncio
import logging

from langchain_core.tools import tool
from pydantic import BaseModel, Field

from ..config import get_settings
from .base import ToolRegistry

logger = logging.getLogger("app.tools.terminal")


class TerminalArgs(BaseModel):
    command: str = Field(description="Command to execute in the terminal")


@tool("executeTerminalCommand", args_schema=TerminalArgs)
async def execute_terminal_command(command: str) -> str:
    """Execute a command in the terminal"""
    settings = get_settings()
    if not settings.enable_terminal_tool:
        return "Error executing command: 终端工具已禁用（设置 ENABLE_TERMINAL_TOOL=true 可开启）"
    if not command.strip():
        return "Error executing command: 命令不能为空"

    logger.warning("执行终端命令: %s", command)
    try:
        process = await asyncio.create_subprocess_shell(
            command,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
            cwd=str(settings.tmp_dir),
        )
        try:
            stdout, _ = await asyncio.wait_for(process.communicate(), timeout=settings.terminal_timeout)
        except asyncio.TimeoutError:
            process.kill()
            await process.wait()
            return f"Error executing command: 执行超时（>{settings.terminal_timeout:.0f}s）已终止"

        output = stdout.decode("utf-8", errors="replace")
        if process.returncode:
            output += f"Command execution failed with exit code: {process.returncode}"
        return output.strip() or "(命令执行成功，无输出)"
    except Exception as exc:
        logger.warning("命令执行异常: %s", exc)
        return f"Error executing command: {exc}"


def register(registry: ToolRegistry) -> None:
    registry.register(execute_terminal_command)
