# yu-ai-agent Python 后端

用 FastAPI + LangChain 重写的原 Spring Boot 后端。**接口路径、端口、SSE 报文格式、工具函数名与原版一致**，前端 `yu-ai-agent-frontend` 无需任何改动。

## 1. 环境要求

- [uv](https://docs.astral.sh/uv/)（依赖与虚拟环境由它管理，本机 0.13.7 验证）
- Python 3.10+（uv 会自动准备，无需手动装）
- 一个阿里云百炼（DashScope）API Key；用本地 Ollama 时可不需要

## 2. 启动（Windows）

```bash
cd D:\yu-ai-agent\backend-python

# 1) 同步依赖
uv sync

# 2) 复制配置模板，编辑 .env 填上你的 key
copy .env.example .env

# 3) 启动
uv run uvicorn app.main:app --host 0.0.0.0 --port 8123 --reload
```

也可以直接双击 `start.cmd`（自动 `uv sync`，缺 `.env` 时会打开记事本让你填 key）。

服务起来后：

- 健康检查：http://localhost:8123/api/health → 返回 `ok`
- 接口文档（替代原来的 Knife4j）：http://localhost:8123/api/docs

### 依赖管理

```bash
uv add 包名          # 新增依赖（自动写入 pyproject.toml 和 uv.lock）
uv remove 包名       # 删除依赖
uv sync              # 按锁文件还原环境
uv lock --upgrade    # 升级依赖并刷新锁文件
```

## 3. 启动前端

```bash
cd D:\yu-ai-agent\yu-ai-agent-frontend
npm install
npm run dev
```

打开 http://localhost:3000。前端开发环境固定请求 `http://localhost:8123/api`，与本服务默认值一致。

## 4. 接口清单

### 4.1 前端在用的接口（保持不变）

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/health` | 健康检查 |
| GET | `/api/ai/love_app/chat/sync?message=&chatId=` | 恋爱大师，同步返回纯文本 |
| GET | `/api/ai/love_app/chat/sse?message=&chatId=` | 恋爱大师，SSE 流式（多轮记忆） |
| GET | `/api/ai/manus/chat?message=` | 超级智能体 YuManus，SSE 逐步返回 |

SSE 报文：每个数据块一行 `data: <文本>`，结束发 `data: [DONE]`，与前端 `EventSource` 的约定一致。

### 4.2 补充能力（对应 Java 版里没暴露成接口的方法）

| 方法 | 路径 | 对应 Java | 说明 |
| --- | --- | --- | --- |
| GET | `/api/ai/love_app/chat/rag?message=&chatId=&status=` | `doChatWithRag` | 知识库问答，`status` 可选「单身/恋爱/已婚」过滤 |
| GET | `/api/ai/love_app/chat/report?message=&chatId=` | `doChatWithReport` | 结构化输出恋爱报告（JSON） |
| GET | `/api/ai/love_app/chat/tools?message=&chatId=` | `doChatWithTools` | 带本地工具调用 |
| GET | `/api/ai/love_app/chat/mcp?message=&chatId=` | `doChatWithMcp` | 带 MCP 工具调用 |
| GET | `/api/ai/manus/chat/sync?message=` | `BaseAgent.run` | 智能体同步执行，返回全部步骤 |
| GET | `/api/ai/rag/search?query=&status=&topK=` | — | 调试用：直接看检索结果，便于调阈值 |
| GET | `/api/ai/tools` | — | 调试用：查看已注册工具 |

## 5. 原 Java 功能对照

| Java 类 / 能力 | Python 对应 | 状态 |
| --- | --- | --- |
| `AiController` / `HealthController` / `CorsConfig` | `app/api/`、`app/main.py` | ✅ |
| `LoveApp.doChat` / `doChatByStream` | `app/services/love_app.py` | ✅ |
| `LoveApp.doChatWithReport`（结构化输出） | `LoveReport` + `with_structured_output` | ✅ |
| `LoveApp.doChatWithRag` | `app/services/love_app.py` + `app/rag/` | ✅ |
| `LoveApp.doChatWithTools` | `LoveToolAgent` | ✅ |
| `LoveApp.doChatWithMcp` | `app/mcp/client.py` | ✅ |
| `MessageWindowChatMemory` | `ChatMemoryStore`（memory 模式） | ✅ |
| `FileBasedChatMemory`（Kryo） | `JsonChatMessageHistory`（file 模式，JSON） | ✅ |
| `MyLoggerAdvisor` | `app/advisors/logging_callback.py`（CallbackHandler） | ✅ |
| `ReReadingAdvisor` | `app/advisors/re_reading.py`（RunnableLambda） | ✅ |
| `LoveAppDocumentLoader` | `app/rag/loader.py` | ✅ |
| `MyTokenTextSplitter` | `RecursiveCharacterTextSplitter`（`app/rag/splitter.py`） | ✅ |
| `MyKeywordEnricher` | `app/rag/enricher.py` | ✅ |
| `LoveAppVectorStoreConfig`（SimpleVectorStore） | `CosineInMemoryVectorStore`（`app/rag/vector_store.py`） | ✅ |
| `LoveAppRagCustomAdvisorFactory`（状态过滤 + 阈值 + topK） | `VectorStoreRetriever` + `similarity_score_threshold` | ✅ |
| `LoveAppContextualQueryAugmenterFactory`（空上下文兜底） | `EMPTY_CONTEXT_REPLY` | ✅ |
| `QueryRewriter` | `app/rag/query_rewriter.py`（LCEL 链） | ✅ |
| `MultiQueryExpanderDemo` | `MultiQueryRetriever` + `app/rag/multi_query.py` | ✅ |
| `BaseAgent` / `ReActAgent` / `ToolCallAgent` | `app/agent/react.py`（LangGraph `create_react_agent`） | ✅ |
| `YuManus` | `app/agent/manus.py`（人设 + 步数配置） | ✅ |
| `ToolRegistration` + 7 个 Tool | `app/tools/`（`@tool` + pydantic `args_schema`） | ✅ |
| `OllamaAiInvoke`（本地模型） | `MODEL_PROVIDER=ollama` + `app/demo/invoke_ollama.py` | ✅ |
| `demo/invoke`（HTTP / SDK / LangChain 三种方式） | `app/demo/` | ✅ |
| `PgVectorVectorStoreConfig` | — | ⚠️ 未启用（Java 版本来就是注释状态） |
| `LoveAppRagCloudAdvisorConfig`（百炼知识库） | — | ⚠️ 未启用（需要付费知识库实例） |
| `yu-image-search-mcp-server`（独立模块） | `mcp_server/` | ✅ 已重写为 Python MCP 服务 |
| `application.yml` | `.env` + `app/config.py` | ✅ |

## 6. 目录结构

```
backend-python/
├─ app/
│  ├─ main.py            # 应用装配：中间件、CORS、路由
│  ├─ config.py          # 环境变量集中定义 + 启动校验
│  ├─ errors.py          # 类型化错误 + 全局错误处理
│  ├─ logging_conf.py    # JSON 日志 + 请求 ID
│  ├─ api/               # 控制器层（解析参数、格式化响应）
│  ├─ services/          # 业务层：模型、记忆（BaseChatMessageHistory）、恋爱大师链、工具注册
│  ├─ agent/             # 智能体：LangGraph create_react_agent、YuManus、恋爱工具智能体
│  ├─ advisors/          # 日志 CallbackHandler / Re2 复读 RunnableLambda
│  ├─ rag/               # 加载、切分、关键词增强、向量库、检索链、查询重写
│  ├─ tools/             # 8 个工具
│  ├─ mcp/               # MCP 客户端
│  ├─ models/            # Pydantic 模型（LoveReport）
│  └─ demo/              # 教学示例：4 种调用方式 + 多查询扩展
├─ mcp_server/           # Python 版图片搜索 MCP 服务端
├─ resources/document/   # 知识库（3 篇恋爱问答 Markdown）
├─ mcp-servers.json      # MCP 服务配置
├─ pyproject.toml        # 依赖唯一来源
├─ uv.lock
├─ .env.example
└─ start.cmd
```

## 7. 关键配置说明

### 7.1 API Key 清单

| Key | 是否必填 | 用途 | 不填的后果 |
| --- | --- | --- | --- |
| `DASHSCOPE_API_KEY` | **必填**（用 Ollama 时可不填） | 对话 + 向量化 | 服务启动失败并给出提示 |
| `SEARCH_API_KEY` | 可选 | SearchAPI 联网搜索工具 | 该工具返回"不可用"，其余正常 |
| `PEXELS_API_KEY` | 可选 | MCP 图片搜索服务 | 图片搜索返回错误提示 |

> Java 版的 `search-api.api-key` 是 `@Value` 注入且无默认值，不填会启动失败；Python 版改成了可选。

### 7.2 其余变量

| 变量 | 说明 |
| --- | --- |
| `MODEL_PROVIDER` | `dashscope`（默认）或 `ollama` |
| `MODEL_NAME` | 默认 `qwen-plus`，可换 `qwen-max` |
| `EMBEDDING_MODEL` / `EMBEDDING_DIMENSIONS` | 默认 `text-embedding-v3` / 1024 |
| `ALLOWED_ORIGINS` | 跨域白名单，`*` 表示全部 |
| `MEMORY_MAX_MESSAGES` | 多轮记忆保留条数，默认 20 |
| `MEMORY_BACKEND` | `memory`（重启清空）或 `file`（落盘 `tmp/chat-memory`） |
| `AGENT_MAX_STEPS` | 智能体最大步数，默认 20 |
| `RAG_ENABLED` / `RAG_TOP_K` / `RAG_SIMILARITY_THRESHOLD` | 知识库开关、返回条数、相似度阈值 |
| `RAG_KEYWORD_ENRICH` | 是否为片段提取关键词元信息（首次建索引会多几次模型调用） |
| `LOGGING_ADVISOR` / `RE_READING_ADVISOR` | 日志 Advisor 默认开，Re2 复读默认关（与 Java 一致） |
| `MCP_ENABLED` / `MCP_CONFIG_PATH` | MCP 开关与配置路径 |
| `ENABLE_TERMINAL_TOOL` | 默认 `false`，设为 `true` 才允许执行终端命令 |

### 7.3 从 Java 版迁移：改了哪些配置

| Java (`application.yml`) | Python (`.env`) | 说明 |
| --- | --- | --- |
| `spring.ai.dashscope.api-key` | `DASHSCOPE_API_KEY` | 必填 |
| `spring.ai.dashscope.chat.options.model` | `MODEL_NAME` | 默认 qwen-plus |
| `server.port: 8123` | `PORT=8123` | 保持一致，前端才不用改 |
| `server.servlet.context-path: /api` | `CONTEXT_PATH=/api` | 保持一致 |
| `spring.profiles.active: local` | `APP_ENV=dev` | 仅影响日志级别 |
| `search-api.api-key` | `SEARCH_API_KEY` | 由必填改为可选 |
| `spring.ai.ollama.base-url` / `chat.model` | `OLLAMA_BASE_URL` / `OLLAMA_MODEL` | 通过 `MODEL_PROVIDER=ollama` 切换 |
| `spring.ai.mcp.client.*` | `mcp-servers.json` + `MCP_ENABLED` | 配置结构基本一致 |
| `spring.ai.vectorstore.pgvector.*` | 无 | 未启用，改用内存向量库 |
| CORS 通配 + allowCredentials | `ALLOWED_ORIGINS=*` | 通配来源时 Cookie 自动关闭（浏览器规范） |

**前端不需要任何配置改动。**

## 8. AI 调用层：LangChain / LangGraph 原生特性

| 能力 | Java（Spring AI） | Python（LangChain 生态） |
| --- | --- | --- |
| 模型客户端 | `ChatClient` + dashscope starter | `ChatOpenAI`（`langchain-openai`） |
| 提示词编排 | `PromptTemplate` / `.system()` | `ChatPromptTemplate` + `MessagesPlaceholder` |
| 链式编排 | Advisor 链 | **LCEL**（`prompt \| model \| StrOutputParser()`） |
| 流式输出 | `Flux<String>` + `SseEmitter` | `chain.astream()` + `StreamingResponse` |
| 工具定义 | `@Tool` / `@ToolParam` | **`@tool` 装饰器 + pydantic `args_schema`** |
| 智能体循环 | 手写 `think/act` + `ToolCallingManager` | **LangGraph `create_react_agent`**（状态图 + `stream_mode="updates"`） |
| 工具结果回填 | `ToolResponseMessage` | `ToolMessage` |
| 结构化输出 | `.entity(LoveReport.class)` | `with_structured_output(LoveReport)` |
| 对话记忆 | `ChatMemory` | **`RunnableWithMessageHistory` + `BaseChatMessageHistory`** |
| 日志 Advisor | `CallAdvisor` / `StreamAdvisor` | `BaseCallbackHandler` |
| 复读 Advisor | 改写 Prompt | `RunnableLambda` 插入链 |
| 向量库 | `SimpleVectorStore` | `InMemoryVectorStore`（子类补 relevance 映射） |
| 检索器 | `VectorStoreDocumentRetriever` + Filter | `VectorStoreRetriever`（`similarity_score_threshold` + filter） |
| 检索增强问答 | `RetrievalAugmentationAdvisor` | **`create_retrieval_chain` + `create_stuff_documents_chain`** |
| 多查询扩展 | `MultiQueryExpander` | **`MultiQueryRetriever`** |
| 文本切分 | `TokenTextSplitter` | `RecursiveCharacterTextSplitter` |
| MCP 工具 | spring-ai mcp client | `langchain-mcp-adapters` + `mcp` |

依赖：`langchain 0.3.30` / `langchain-core 0.3.86` / `langchain-openai 0.3.8` / `langgraph 1.0.1` / `langchain-mcp-adapters 0.1.14` / `mcp 1.27.2`。

### 8.1 简历可直接复用的技术点

- 基于 **LangChain LCEL** 编排对话链：`ChatPromptTemplate` + `MessagesPlaceholder` + `StrOutputParser`，一套链同时支持同步与流式（`ainvoke` / `astream`）。
- 用 **LangGraph `create_react_agent`** 构建 ReAct 智能体，通过 `stream_mode="updates"` 逐步推送「工具调用 → 工具结果 → 最终回答」，替代手写 think/act 循环。
- 用 **`@tool` + pydantic `args_schema`** 定义 8 个工具（文件读写 / PDF 生成 / 资源下载 / 网页抓取 / 联网搜索 / 终端 / 终止），类型安全且 schema 自动生成。
- RAG 全链路使用 LangChain 原生组件：`RecursiveCharacterTextSplitter` → `InMemoryVectorStore` → `VectorStoreRetriever`（相似度阈值 + 元数据过滤）→ `create_retrieval_chain`；多路召回用 `MultiQueryRetriever`。
- 会话记忆用 **`RunnableWithMessageHistory` + 自定义 `BaseChatMessageHistory`**（内存/JSON 双实现，带窗口裁剪）。
- `with_structured_output` 实现 JSON 结构化输出；`BaseCallbackHandler` 做全链路请求/响应日志；MCP 工具通过 `langchain-mcp-adapters` 接入 stdio 服务端。

## 9. 已补齐的能力怎么用

### 9.1 RAG 知识库问答

启动后用 `/api/ai/love_app/chat/rag`。首次请求会懒加载建索引（日志里能看到「知识库加载完成: 15 个问答片段」「向量库就绪」），之后复用。

流程：查询重写（LCEL 小链）→ `VectorStoreRetriever`（`status` 过滤 + `similarity_score_threshold` + topK）→ `create_retrieval_chain` 生成回答；检索不到时返回兜底话术。

想要多路召回，把 `RAG_MULTI_QUERY` 设为 `true`，会改用 LangChain 内置的 `MultiQueryRetriever`（多花一次模型调用）。

调参建议：先调 `/api/ai/rag/search` 看命中情况，再决定 `RAG_SIMILARITY_THRESHOLD`。

### 9.2 MCP 工具

1. `mcp-servers.json` 里给图片搜索填上 `PEXELS_API_KEY`。
2. `.env` 设 `MCP_ENABLED=true`。
3. 调 `/api/ai/love_app/chat/mcp?message=帮我搜几张咖啡图片`。

内置的 `mcp_server/` 就是原 `yu-image-search-mcp-server` 的 Python 版，通过 stdio 被主服务拉起。

### 9.3 文件持久化记忆

`.env` 设 `MEMORY_BACKEND=file`，会话会写到 `tmp/chat-memory/<chatId>.json`，重启后仍在。

### 9.4 教学示例

```bash
uv run python -m app.demo.invoke_http       # 原生 HTTP
uv run python -m app.demo.invoke_sdk        # 官方 SDK
uv run python -m app.demo.invoke_langchain  # LangChain
uv run python -m app.demo.invoke_ollama     # 本地 Ollama
uv run python -m app.demo.multi_query_demo  # 多查询扩展
```

## 10. 已知差异与未迁移

- 会话记忆默认在内存里（Java 默认也是），需要持久化把 `MEMORY_BACKEND` 改成 `file`。
- `PgVectorVectorStoreConfig` 未启用：Java 版本来是注释状态，本版用内存向量库，无需数据库。
- `LoveAppRagCloudAdvisorConfig`（百炼云端知识库）未实现：需要先在百炼控制台创建知识库实例，属于付费能力。
- 终端工具默认关闭，且限定工作目录与 30 秒超时。
- MCP 配置里的命令用 `uv run python -m mcp_server.server`，跨平台可用；如改成绝对路径需自行调整。
