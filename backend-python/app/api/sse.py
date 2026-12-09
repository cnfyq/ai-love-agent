"""SSE 报文封装：按 text/event-stream 规范逐行加 data: 前缀，末行发 [DONE] 供前端收尾。"""
SSE_DONE = "[DONE]"

SSE_HEADERS = {
    "Cache-Control": "no-cache",
    "Connection": "keep-alive",
    "X-Accel-Buffering": "no",  # 关闭 Nginx 缓冲，否则流式会被攒成一整块
}


def sse_pack(text: str) -> str:
    lines = str(text).split("\n")
    return "".join(f"data: {line}\n" for line in lines) + "\n"


def sse_done() -> str:
    return sse_pack(SSE_DONE)
