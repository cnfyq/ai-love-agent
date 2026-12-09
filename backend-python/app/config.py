"""集中配置：全部来自环境变量，启动时统一校验。"""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """所有配置项的唯一定义处，禁止在业务代码里硬编码。"""

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # 服务
    app_env: str = "dev"
    host: str = "0.0.0.0"
    port: int = 8123
    context_path: str = "/api"
    allowed_origins: str = "*"

    # 模型
    provider: str = "dashscope"  # dashscope | ollama
    dashscope_api_key: str = ""
    dashscope_base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    model_name: str = "qwen-plus"
    ollama_base_url: str = "http://localhost:11434/v1"
    ollama_model: str = "gemma3:1b"
    ollama_embedding_model: str = "nomic-embed-text"
    request_timeout: float = 120.0

    # 向量模型（RAG）
    embedding_model: str = "text-embedding-v3"
    embedding_dimensions: int = 1024

    # 业务
    memory_max_messages: int = 20
    memory_backend: str = "memory"  # memory | file
    memory_dir: str = ""
    agent_max_steps: int = 20
    search_api_key: str = ""
    file_base_dir: str = ""
    enable_terminal_tool: bool = False
    terminal_timeout: float = 30.0

    # RAG
    rag_enabled: bool = True
    rag_top_k: int = 3
    rag_similarity_threshold: float = 0.5
    rag_keyword_enrich: bool = True
    # 多查询召回（LangChain MultiQueryRetriever），会多花一次模型调用
    rag_multi_query: bool = False

    # Advisor（对应 Java 的 MyLoggerAdvisor / ReReadingAdvisor）
    logging_advisor: bool = True
    re_reading_advisor: bool = False

    # MCP 客户端
    mcp_enabled: bool = False
    mcp_config_path: str = ""

    @property
    def is_dev(self) -> bool:
        return self.app_env.lower() in ("dev", "local")

    @property
    def is_ollama(self) -> bool:
        return self.provider.lower() == "ollama"

    @property
    def origins(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]

    @property
    def tmp_dir(self) -> Path:
        """生成文件的根目录，对应 Java 版的 user.dir/tmp。"""
        return Path(self.file_base_dir) if self.file_base_dir else BASE_DIR / "tmp"

    @property
    def memory_path(self) -> Path:
        return Path(self.memory_dir) if self.memory_dir else self.tmp_dir / "chat-memory"

    @property
    def mcp_config_file(self) -> Path:
        return Path(self.mcp_config_path) if self.mcp_config_path else BASE_DIR / "mcp-servers.json"

    @property
    def search_enabled(self) -> bool:
        return bool(self.search_api_key and not self.search_api_key.startswith("你的"))

    def ensure_ready(self) -> None:
        """启动时调用；配置缺失立刻失败，而不是等到第一个请求才报错。"""
        problems: list[str] = []
        if self.is_ollama:
            if not self.ollama_base_url:
                problems.append("MODEL_PROVIDER=ollama 时必须配置 OLLAMA_BASE_URL")
        else:
            key = self.dashscope_api_key.strip()
            if not key or key in ("your-api-key", "your-api-key-here", "sk-xxx"):
                problems.append("DASHSCOPE_API_KEY 未填写真实值（请在 .env 中配置阿里云百炼 API Key）")
        if self.memory_backend not in ("memory", "file"):
            problems.append(f"MEMORY_BACKEND 只能是 memory 或 file，当前为 {self.memory_backend}")
        if self.provider.lower() not in ("dashscope", "ollama"):
            problems.append(f"MODEL_PROVIDER 只能是 dashscope 或 ollama，当前为 {self.provider}")
        if problems:
            raise RuntimeError("配置校验失败：\n- " + "\n- ".join(problems))


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
