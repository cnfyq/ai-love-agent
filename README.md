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

## 实现要点

- **对话链路**：前端 → `/api` 路由 → `services/love_app.py` → LangChain 模型（DashScope 或 Ollama）；流式回复走 SSE 单独路由。
- **记忆**：`RunnableWithMessageHistory` 管理上下文，存储后端由 `MEMORY_BACKEND` 控制（memory / file），`MEMORY_MAX_MESSAGES` 限制保留条数。
- **RAG**：文档加载 → Token 切分 → 向量化 → PgVector；检索前做查询改写与多查询扩展，检索后按 `RAG_SIMILARITY_THRESHOLD` 过滤。
- **工具**：`ToolRegistry` 统一注册，`@tool` + Pydantic 参数模型；终端工具默认关闭（`ENABLE_TERMINAL_TOOL`），属高危能力。
- **Agent**：ReAct 循环交给 LangGraph，`ManusAgent` 与 `LoveToolAgent` 共用基类，靠 `AGENT_MAX_STEPS` 与 `doTerminate` 收敛任务。

## 常见问题

**1. 启动后一调用模型就报鉴权错误**

`.env` 里的 `DASHSCOPE_API_KEY` 是占位值，需要换成自己在阿里云百炼申请的 Key；也可以把 `MODEL_PROVIDER` 改为 `ollama`，走本地模型（需先 `ollama pull` 对应模型）。

**2. `pip install -e .` 安装很慢**

换国内镜像：`pip install -e . -i https://pypi.tuna.tsinghua.edu.cn/simple`

**3. 开启 `RAG_ENABLED` 后检索结果为空**

需要先在 PgVector 中完成文档入库（见 `app/rag/` 下的加载与切分逻辑），并确认 `EMBEDDING_MODEL` 与向量维度 `EMBEDDING_DIMENSIONS` 匹配。

**4. 推送时报 `schannel: server closed abruptly`**

国内网络访问 GitHub 时的常见 TLS 重置，给 Git 配上代理即可：

```bash
git config http.proxy http://127.0.0.1:你的代理端口
```

