"""多查询扩展演示（对应 MultiQueryExpanderDemo）。"""
from __future__ import annotations

import asyncio

from ..rag.multi_query import expand_queries


async def main() -> None:
    queries = await expand_queries("谁是程序员鱼皮啊？", count=3)
    for index, query in enumerate(queries, start=1):
        print(f"{index}. {query}")


if __name__ == "__main__":
    asyncio.run(main())
