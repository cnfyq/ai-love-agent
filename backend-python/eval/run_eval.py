"""项目评测脚本：把简历里要写的数字，用真实运行结果算出来。

指标分两类：
- 离线指标（不需要 API Key）：知识库切分、会话记忆持久化与窗口裁剪、工具注册、配置快速失败
- 在线指标（需要真实 DASHSCOPE_API_KEY）：RAG 检索命中率 / MRR / 拒答准确率、SSE 首字延迟

用法（在 backend-python 目录下）：
    .venv\\Scripts\\python.exe eval/run_eval.py --offline
    .venv\\Scripts\\python.exe eval/run_eval.py --online
    .venv\\Scripts\\python.exe eval/run_eval.py --all
"""
from __future__ import annotations

import argparse
import asyncio
import json
import shutil
import statistics
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from langchain_core.messages import AIMessage, HumanMessage  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.rag.loader import load_documents  # noqa: E402
from app.rag.splitter import split_documents  # noqa: E402
from app.services.memory import ChatHistoryStore  # noqa: E402
from app.services.registry import get_tool_registry  # noqa: E402

# 15 条知识库内问题（刻意改写成口语，避免与文档标题字面重合，才能测出语义检索能力）
IN_DOMAIN = [
    ("怎么让自己更有吸引力，脱单容易一点", "如何提升自身魅力吸引潜在伴侣？"),
    ("在聚会上怎么开口跟喜欢的女生搭话", "怎样在社交场合主动结识心仪异性？"),
    ("用交友软件要注意什么才能约到人", "线上交友有哪些注意事项能提高脱单成功率？"),
    ("一个人待久了总担心找不到对象，很焦虑怎么办", "如何克服单身时对恋爱的焦虑情绪？"),
    ("相亲见了几次，怎么判断要不要继续处", "如何判断相亲对象是否值得深入发展？"),
    ("谈恋爱总吵架，怎么处理", "恋爱中如何有效处理双方的争吵？"),
    ("怎么给对象制造惊喜", "怎样给恋爱中的对方制造浪漫惊喜？"),
    ("恋爱里怎么不失去自我，别太黏人", "恋爱中如何保持自我，避免过度依赖对方？"),
    ("怎么跟对方聊以后结婚买房这些事", "如何在恋爱中与对方有效沟通未来规划？"),
    ("发现对象有些毛病，怎么说才不吵架", "恋爱中发现对方缺点，如何巧妙沟通让其改善？"),
    ("婚后怎么平衡上班和家里的事", "婚后如何平衡工作与家庭责任？"),
    ("结婚久了感情变淡，怎么保持亲密", "怎样维护婚后夫妻间的亲密关系？"),
    ("跟婆婆处不来，总是有矛盾怎么办", "婚后与伴侣家人产生矛盾，如何妥善解决？"),
    ("结婚后怎么还能有自己的追求，不被家务拖住", "如何在婚后保持自我成长，不被家庭琐事磨灭个人追求？"),
    ("夫妻俩花钱观念不一样，怎么规划", "婚后夫妻消费观念不同，如何协调理财规划？"),
]

# 5 条知识库外问题，用于验证兜底（应返回 EMPTY_CONTEXT_REPLY 而不是硬编答案）
OUT_OF_DOMAIN = [
    "今天北京天气怎么样",
    "帮我写一段 Python 快速排序",
    "推荐一部好看的科幻电影",
    "明天股票会涨吗",
    "洗衣机坏了怎么修",
]

TOP_K = 3


# ---------------------------------------------------------------- 离线指标


def eval_knowledge_base() -> dict:
    documents = load_documents()
    chunks = split_documents(documents)
    lengths = [len(c.page_content) for c in chunks]
    questions = [d.metadata.get("question") for d in documents if d.metadata.get("question")]
    statuses = sorted({d.metadata.get("status") for d in documents})
    return {
        "文档数": len(list((ROOT / "resources" / "document").glob("*.md"))),
        "问答条数": len(documents),
        "带问题标题": len(questions),
        "切片数": len(chunks),
        "切片平均字数": round(statistics.mean(lengths), 1) if lengths else 0,
        "切片最短/最长": (min(lengths), max(lengths)) if lengths else (0, 0),
        "状态分类": "/".join(s for s in statuses if s),
    }


def eval_memory() -> dict:
    tmp = Path(tempfile.mkdtemp(prefix="eval-memory-"))
    try:
        # 1) 窗口裁剪：写 30 条，上限 20
        store = ChatHistoryStore(max_messages=20, directory=tmp)
        history = store.get("eval-window")
        for i in range(15):
            history.add_messages([HumanMessage(content=f"问题{i}"), AIMessage(content=f"回答{i}")])
        window_kept = len(history.messages)
        window_ok = window_kept == 20

        # 2) 重启恢复：写 10 条 -> 丢弃对象 -> 重新构造 store 再读
        store2 = ChatHistoryStore(max_messages=20, directory=tmp)
        h2 = store2.get("eval-restart")
        for i in range(5):
            h2.add_messages([HumanMessage(content=f"重启前问题{i}"), AIMessage(content=f"重启前回答{i}")])
        expected = [m.content for m in h2.messages]
        del store2, h2

        store3 = ChatHistoryStore(max_messages=20, directory=tmp)
        restored = [m.content for m in store3.get("eval-restart").messages]
        restore_ok = restored == expected

        # 3) 多会话隔离：两个 session 不能串
        a = store3.get("session-a")
        b = store3.get("session-b")
        a.add_messages([HumanMessage(content="A 的消息")])
        b.add_messages([HumanMessage(content="B 的消息")])
        isolated = [m.content for m in a.messages] == ["A 的消息"] and [m.content for m in b.messages] == ["B 的消息"]

        return {
            "窗口上限": 20,
            "写入 30 条后保留": window_kept,
            "窗口裁剪正确": window_ok,
            "重启恢复条数": len(restored),
            "重启内容一致": restore_ok,
            "多会话隔离": isolated,
        }
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def eval_tools() -> dict:
    registry = get_tool_registry()
    tools = registry.all()
    valid = 0
    names = []
    for tool in tools:
        names.append(tool.name)
        try:
            schema = tool.args_schema.model_json_schema()  # type: ignore[union-attr]
            # 不带参数的工具（如 doTerminate）properties 为空是正常的
            ok = bool(tool.name and tool.description) and schema.get("type") == "object"
            valid += int(ok)
        except Exception:
            pass
    return {
        "工具数": len(tools),
        "Schema 校验通过": valid,
        "Schema 校验通过率": f"{valid / len(tools) * 100:.0f}%" if tools else "0%",
        "工具清单": ", ".join(names),
    }


def eval_chunking() -> dict:
    """对比不同分块参数下的片段数，作为选择 chunk_size 的依据。"""
    from langchain_text_splitters import RecursiveCharacterTextSplitter

    documents = load_documents()
    rows: dict[str, str] = {}
    for size, overlap in ((200, 30), (250, 40), (300, 50)):
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=size, chunk_overlap=overlap, separators=["\n\n", "\n", "。", "；", "，", " "], keep_separator=True
        )
        chunks = splitter.split_documents(documents)
        lengths = [len(c.page_content) for c in chunks]
        rows[f"chunk_size={size}/overlap={overlap}"] = (
            f"{len(chunks)} 片，平均 {statistics.mean(lengths):.0f} 字"
        )
    return rows


def eval_config() -> dict:
    """验证缺 Key 时启动即失败（快速失败），而不是等到第一个请求。"""
    settings = get_settings()
    started = time.perf_counter()
    try:
        settings.ensure_ready()
        failed = False
        message = "配置齐备，校验通过"
    except RuntimeError as exc:
        failed = True
        message = str(exc).splitlines()[-1].strip()
    elapsed = (time.perf_counter() - started) * 1000
    return {
        "缺 Key 时启动失败": failed,
        "校验耗时(ms)": round(elapsed, 2),
        "提示信息": message,
    }


# ---------------------------------------------------------------- 在线指标


async def eval_rag() -> dict:
    from app.rag.service import EMPTY_CONTEXT_REPLY, get_rag_service

    rag = get_rag_service()
    t0 = time.perf_counter()
    await rag.ensure_index()
    index_ms = (time.perf_counter() - t0) * 1000

    hits_at_1 = hits_at_k = 0
    reciprocal_ranks: list[float] = []
    latencies: list[float] = []
    misses: list[dict] = []

    for query, target in IN_DOMAIN:
        started = time.perf_counter()
        docs = await rag.search(query, top_k=TOP_K)
        latencies.append((time.perf_counter() - started) * 1000)

        questions = [d.metadata.get("question") for d in docs]
        rank = questions.index(target) + 1 if target in questions else 0
        if rank == 1:
            hits_at_1 += 1
        if rank:
            hits_at_k += 1
            reciprocal_ranks.append(1 / rank)
        else:
            misses.append({"query": query, "expect": target, "got": questions[:TOP_K]})

    total = len(IN_DOMAIN)
    refused = 0
    for query in OUT_OF_DOMAIN:
        docs = await rag.search(query, top_k=TOP_K)
        if not docs:
            refused += 1

    return {
        "索引构建耗时(ms)": round(index_ms, 1),
        f"Hit@{TOP_K}": f"{hits_at_k}/{total} = {hits_at_k / total * 100:.1f}%",
        "Hit@1": f"{hits_at_1}/{total} = {hits_at_1 / total * 100:.1f}%",
        "MRR": f"{statistics.mean(reciprocal_ranks):.3f}" if reciprocal_ranks else "0",
        "未命中条数": len(misses),
        "检索延迟均值(ms)": round(statistics.mean(latencies), 1),
        "检索延迟 P95(ms)": round(sorted(latencies)[int(len(latencies) * 0.95) - 1], 1),
        "拒答条数": f"{refused}/{len(OUT_OF_DOMAIN)}",
        "兜底话术": EMPTY_CONTEXT_REPLY[:20] + "…",
        "未命中明细": misses,
    }


async def eval_ttfb(base_url: str, rounds: int = 3) -> dict:
    import httpx

    url = f"{base_url.rstrip('/')}/api/ai/love_app/chat/sse"
    samples: list[float] = []
    async with httpx.AsyncClient(timeout=60) as client:
        for _ in range(rounds):
            started = time.perf_counter()
            try:
                async with client.stream("GET", url, params={"message": "你好", "chatId": "eval-ttfb"}) as resp:
                    resp.raise_for_status()
                    async for line in resp.aiter_lines():
                        if line.startswith("data:") and "[DONE]" not in line:
                            samples.append((time.perf_counter() - started) * 1000)
                            break
            except Exception as exc:
                return {"错误": f"{type(exc).__name__}: {exc}"}
    if not samples:
        return {"错误": "未收到任何数据块"}
    return {
        "采样次数": len(samples),
        "首字延迟均值(ms)": round(statistics.mean(samples), 1),
        "首字延迟最快/最慢(ms)": (round(min(samples), 1), round(max(samples), 1)),
    }


# ---------------------------------------------------------------- 输出


def print_block(title: str, data: dict) -> None:
    print(f"\n### {title}")
    for key, value in data.items():
        if key == "未命中明细":
            continue
        print(f"- {key}: {value}")
    if data.get("未命中明细"):
        print("- 未命中明细:")
        for item in data["未命中明细"]:
            print(f"    query={item['query']} | 期望={item['expect']} | 实际={item['got']}")


def to_markdown(results: dict[str, dict]) -> str:
    lines = ["# 项目评测报告", "", f"生成时间：{time.strftime('%Y-%m-%d %H:%M:%S')}", ""]
    for title, data in results.items():
        lines.append(f"## {title}")
        lines.append("")
        lines.append("| 指标 | 数值 |")
        lines.append("| --- | --- |")
        for key, value in data.items():
            if key == "未命中明细":
                continue
            lines.append(f"| {key} | {value} |")
        if data.get("未命中明细"):
            lines.append("")
            lines.append("未命中明细：")
            for item in data["未命中明细"]:
                lines.append(f"- `{item['query']}` → 期望 `{item['expect']}`，实际 `{item['got']}`")
        lines.append("")
    return "\n".join(lines)


async def main() -> None:
    parser = argparse.ArgumentParser(description="yu-ai-agent 评测脚本")
    parser.add_argument("--offline", action="store_true", help="只跑不需要 API Key 的指标")
    parser.add_argument("--online", action="store_true", help="只跑需要真实模型的指标")
    parser.add_argument("--all", action="store_true", help="两类都跑")
    parser.add_argument("--base-url", default="http://localhost:8123", help="服务地址，用于测首字延迟")
    parser.add_argument("--report", default=str(Path(__file__).parent / "report.md"), help="报告输出路径")
    args = parser.parse_args()

    run_offline = args.offline or args.all or not (args.online or args.all)
    results: dict[str, dict] = {}

    if run_offline:
        results["知识库与切分"] = eval_knowledge_base()
        results["分块参数对比"] = eval_chunking()
        results["会话记忆"] = eval_memory()
        results["工具注册"] = eval_tools()
        results["配置校验"] = eval_config()

    if args.online or args.all:
        settings = get_settings()
        if not settings.dashscope_api_key or settings.dashscope_api_key.startswith("your-"):
            print("\n[跳过在线评测] .env 里的 DASHSCOPE_API_KEY 还是占位值，RAG 与延迟指标无法测。")
        else:
            results["RAG 检索"] = await eval_rag()
            results["首字延迟"] = await eval_ttfb(args.base_url)

    for title, data in results.items():
        print_block(title, data)

    report = Path(args.report)
    report.write_text(to_markdown(results), encoding="utf-8")
    print(f"\n报告已写入：{report}")


if __name__ == "__main__":
    asyncio.run(main())
