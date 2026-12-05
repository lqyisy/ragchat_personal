"""配置中心：从 .env 读取所有环境变量，全局只读一份。"""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # ---- 百炼 DashScope ----
    dashscope_api_key: str = ""
    dashscope_base_url: str = ""
    dashscope_workspace: str = ""
    dashscope_region: str = "cn-beijing"
    dashscope_protocol: str = ""
    llm_model: str = "qwen-plus"
    embed_model: str = "text-embedding-v3"
    embed_dim: int = 1024  # text-embedding-v3 默认输出 1024 维

    # ---- Milvus ----
    milvus_host: str = "localhost"
    milvus_port: int = 19530
    collection_name: str = "rag_docs"

    # ---- RAG 参数 ----
    chunk_size: int = 500      # 每块字符数
    chunk_overlap: int = 50    # 相邻块重叠字符数
    top_k: int = 4             # 最终喂给 LLM 的片段数

    # ---- P2a: 检索质量 ----
    retrieval_score_threshold: float = 0.3  # cosine 分数低于此值丢弃
    rerank_enabled: bool = True             # 是否启用云端重排
    rerank_model: str = "gte-rerank-v2"        # DashScope 重排模型
    rerank_recall_top_n: int = 20           # 召回阶段从 Milvus 取多少条给 rerank
    hybrid_search_enabled: bool = True      # 是否启用 Milvus + Elasticsearch 混合检索
    hybrid_recall_top_n: int = 20            # 两路检索各自召回数量
    rrf_k: int = 60                          # RRF 平滑常数

    # ---- P0: 数据库（PostgreSQL）----
    # 格式：postgresql+psycopg2://user:pass@host:5432/dbname
    database_url: str = "postgresql+psycopg2://rag:rag@localhost:5432/ragchat"

    # ---- P0: JWT / 认证 ----
    jwt_secret_key: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7

    # 首个管理员：启动时若用户表为空且此项已配置，则自动种子一个管理员
    initial_admin_username: str = ""
    initial_admin_password: str = ""

    # ---- P0: 上传 / 限流 ----
    upload_max_size_mb: int = 20          # 单文件上传上限（MB）
    rate_limit_per_minute: int = 20       # 普通接口按用户限流（次/分钟）
    login_rate_limit_per_minute: int = 5  # 登录接口按 IP 限流（防爆破）

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    elasticsearch_url: str = "http://localhost:9200"
    elasticsearch_index: str = "rag_documents"


settings = Settings()
