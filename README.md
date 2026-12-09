# 知心 AI · 情感陪伴智能体

一个面向情感咨询场景的 AI 智能体后端，具备多轮对话记忆、RAG 知识库检索与工具自主调用能力；配套 Vue 3 前端。

> 说明：本项目的业务设计与前端模板参考了公开课程《AI 超级智能体》，**后端为 Python 版本自主实现**（LangChain / LangGraph 替代原 Java + Spring AI 方案），并补充了 MCP 客户端多服务装载、模型运行时切换等改动。

## 功能

- **多轮对话记忆**：`RunnableWithMessageHistory` 管理上下文，支持内存缓存与文件持久化
- **RAG 知识库问答**：文档按 token 切块写入 PgVector，检索时做查询改写与相似度阈值过滤
- **ReAct 自主规划**：基于 LangGraph `create_react_agent`，以最大步数与 `doTerminate` 工具控制终止
- **工具调用**：`@tool` + Pydantic 参数模型注册 7 类内置工具（联网搜索 / 网页抓取 / 文件读写 / 资源下载 / PDF 生成 / 终端 / 终止）
- **MCP 扩展**：自研图片搜索 MCP 服务，客户端支持 stdio 与 SSE 两种传输，可从配置并行装载多个外部服务
- **多模型接入**：通义千问（阿里云百炼）与本地 Ollama，按 `MODEL_PROVIDER` 运行时切换
- **流式输出**：`StreamingResponse` + SSE 打字机式返回，全链路 async
- **可观测**：Advisor 挂载调用日志与 Re-Reading 增强

## 技术栈

Python 3.12 / FastAPI / LangChain / LangGraph / PgVector / MCP / SSE / Vue 3 + Vite

## 目录结构

```
backend-python/
├── app/
│   ├── agent/       # ReAct、ToolCall、Manus 等智能体实现
│   ├── advisors/    # 日志与 Re-Reading 中间件
│   ├── api/         # 路由：对话、SSE、健康检查
│   ├── mcp/         # MCP 客户端（stdio / SSE）
│   ├── rag/         # 文档加载、切分、向量检索
│   ├── tools/       # 工具注册与实现
│   └── config.py    # 配置集中管理
├── .env.example     # 环境变量模板（复制为 .env 后填入自己的密钥）
└── pyproject.toml
yu-ai-agent-frontend/   # Vue 3 + Vite 前端
```

## 快速开始

### 后端

```bash
cd backend-python
cp .env.example .env          # 然后把里面的 your-api-key 换成自己的密钥
python -m venv .venv
source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -e .              # 或 uv sync
python -m uvicorn app.main:app --reload --port 8123
```

主要环境变量（详见 `.env.example`）：

| 变量 | 说明 |
| --- | --- |
| `DASHSCOPE_API_KEY` | 阿里云百炼 API Key，需自行申请 |
| `MODEL_PROVIDER` | `dashscope` 或 `ollama` |
| `SEARCH_API_KEY` | 联网搜索工具所需密钥，可选 |
| `PEXELS_API_KEY` | 图片搜索 MCP 服务密钥，可选 |
| `RAG_ENABLED` / `RAG_TOP_K` | RAG 开关与召回条数 |

### 前端

```bash
cd yu-ai-agent-frontend
npm install
npm run dev                   # 默认代理到 http://localhost:8123
```

## 注意

仓库内**不含任何真实密钥**。`.env` 已被 `.gitignore` 排除，请勿提交。
