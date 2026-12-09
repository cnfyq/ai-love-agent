"""原生 HTTP 调用（对应 HttpAiInvoke）：不依赖任何 SDK，直接打百炼的 generation 接口。"""
from __future__ import annotations

import asyncio
import json

import httpx

from ..config import get_settings

URL = "https://dashscope.aliyuncs.com/api/v1/services/aigc/text-generation/generation"


async def main() -> None:
    settings = get_settings()
    payload = {
        "model": settings.model_name,
        "input": {
            "messages": [
                {"role": "system", "content": "You are a helpful assistant."},
                {"role": "user", "content": "你是谁？"},
            ]
        },
        "parameters": {"result_format": "message"},
    }
    async with httpx.AsyncClient(timeout=60) as client:
        response = await client.post(
            URL,
            headers={"Authorization": f"Bearer {settings.dashscope_api_key}", "Content-Type": "application/json"},
            content=json.dumps(payload, ensure_ascii=False).encode(),
        )
        response.raise_for_status()
        print(json.dumps(response.json(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
