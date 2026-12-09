"""类型化错误体系 + 全局错误处理，客户端只会看到规范化结构，不会看到堆栈。"""
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from .logging_conf import request_id_ctx

logger = logging.getLogger("app.error")


class AppError(Exception):
    """业务异常基类：带 HTTP 状态码和稳定的错误码。"""

    status_code = 500
    code = "internal_error"

    def __init__(self, message: str, *, status_code: int | None = None, code: str | None = None):
        super().__init__(message)
        self.message = message
        if status_code is not None:
            self.status_code = status_code
        if code is not None:
            self.code = code


class ConfigError(AppError):
    status_code = 500
    code = "config_error"


class ValidationError(AppError):
    status_code = 422
    code = "invalid_request"


class UpstreamError(AppError):
    """上游大模型 / 第三方服务失败。"""

    status_code = 502
    code = "upstream_error"


class ToolError(AppError):
    status_code = 500
    code = "tool_error"


def _payload(code: str, message: str) -> dict:
    return {"code": code, "message": message, "request_id": request_id_ctx.get()}


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError) -> JSONResponse:
        logger.warning("%s: %s", exc.code, exc.message)
        return JSONResponse(status_code=exc.status_code, content=_payload(exc.code, exc.message))

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        # 把 FastAPI 的字段校验错误压成一句可读文案
        details = "; ".join(
            f"{'.'.join(str(p) for p in err.get('loc', [])[1:])}: {err.get('msg', '')}"
            for err in exc.errors()
        )
        return JSONResponse(status_code=422, content=_payload("invalid_request", f"参数校验失败：{details}"))

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=_payload("http_error", str(exc.detail)),
        )

    @app.exception_handler(Exception)
    async def _unhandled(_: Request, exc: Exception) -> JSONResponse:
        logger.exception("未处理异常: %s", exc)
        return JSONResponse(status_code=500, content=_payload("internal_error", "服务器内部错误，请稍后重试"))
