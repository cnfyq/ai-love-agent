"""官方 SDK 调用（对应 SdkAiInvoke）：Java 用 dashscope-sdk，Python 这里用 openai SDK。"""
from __future__ import annotations

from openai import OpenAI

from ..config import get_settings


def main() -> None:
    settings = get_settings()
    client = OpenAI(api_key=settings.dashscope_api_key, base_url=settings.dashscope_base_url)
    result = client.chat.completions.create(
        model=settings.model_name,
        messages=[{"role": "user", "content": "我是程序员鱼皮，这是编程导航 codefather.cn 的 AI 超级智能体原创项目"}],
    )
    print(result.choices[0].message.content)


if __name__ == "__main__":
    main()
