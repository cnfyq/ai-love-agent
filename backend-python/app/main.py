"""应用入口：装配日志、错误处理、CORS、路由。"""
from __future__ import annotations

import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .api import ai_router, health_router
from .config import get_settings
from .errors import ConfigError, register_error_handlers
from .logging_conf import access_logger, request_id_ctx, setup_logging

logger = logging.getLogger("app.main")


class RequestContextMiddleware:
    """纯 ASGI 中间件：注入请求 ID 并记录访问日志（不缓冲响应，兼容 SSE）。"""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        headers = dict(scope.get("headers") or [])
        request_id = (headers.get(b"x-request-id") or b"").decode() or uuid.uuid4().hex[:12]
        token = request_id_ctx.set(request_id)
        started = time.perf_counter()

        async def send_with_request_id(message):
            if message["type"] == "http.response.start":
                message.setdefault("headers", []).append((b"x-request-id", request_id.encode()))
            await send(message)

        try:
            await self.app(scope, receive, send_with_request_id)
        finally:
            elapsed = (time.perf_counter() - started) * 1000
            access_logger().info("%s %s %.1fms", scope["method"], scope["path"], elapsed)
            request_id_ctx.reset(token)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    try:
        settings.ensure_ready()
    except RuntimeError as exc:
        logger.error("%s", exc)
        raise ConfigError(str(exc)) from exc

    settings.tmp_dir.mkdir(parents=True, exist_ok=True)
    logger.info(
        "服务启动: env=%s provider=%s model=%s 工具数=%s 记忆=%s RAG=%s MCP=%s 终端工具=%s",
        settings.app_env,
        settings.provider,
        settings.model_name if not settings.is_ollama else settings.ollama_model,
        len(_tool_count()),
        settings.memory_backend,
        "开启" if settings.rag_enabled else "关闭",
        "开启" if settings.mcp_enabled else "关闭",
        "开启" if settings.enable_terminal_tool else "关闭",
    )
    yield
    logger.info("服务已停止")


def _tool_count() -> list:
    from .api.deps import get_tool_registry

    return get_tool_registry().all()


def create_app() -> FastAPI:
    settings = get_settings()
    setup_logging("DEBUG" if settings.is_dev else "INFO")

    app = FastAPI(
        title="yu-ai-agent (Python)",
        description="AI 恋爱大师 + 超级智能体 YuManus 的 Python 重写版",
        version="1.0.0",
        lifespan=lifespan,
        docs_url=f"{settings.context_path}/docs",
        redoc_url=None,
        openapi_url=f"{settings.context_path}/openapi.json",
    )

    app.add_middleware(RequestContextMiddleware)

    allow_all = settings.origins == ["*"]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.origins,
        # 通配来源时不能带 Cookie，否则浏览器会拒绝响应
        allow_credentials=not allow_all,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["*"],
        expose_headers=["*"],
    )

    register_error_handlers(app)
    app.include_router(health_router, prefix=settings.context_path)
    app.include_router(ai_router, prefix=settings.context_path)

    @app.get("/", include_in_schema=False)
    async def root():
        return JSONResponse(
            {
                "service": "yu-ai-agent",
                "docs": f"{settings.context_path}/docs",
                "health": f"{settings.context_path}/health",
            }
        )

    return app


app = create_app()
