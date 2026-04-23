from functools import lru_cache
import logging
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "PortMind"
    api_prefix: str = "/api"
    cors_origins: str = "http://localhost:5173,http://localhost:3000"
    assistant_name: str = "PortMind"
    prompt_version: str = "2026-04-portmind-v2"
    log_level: str = "INFO"

    database_url: str = "postgresql+psycopg://postgres:postgres@postgres:5432/port_rag"
    uploads_dir: Path = Path("./data/uploads")

    qdrant_url: str = "http://qdrant:6333"
    qdrant_collection_name: str = "port_knowledge_chunks"
    port_ops_service_url: str = "http://port-ops-service:8080"

    ollama_url: str = "http://ollama:11434"
    planner_provider: str = "ollama"
    planner_model: str = "qwen3:8b"
    answer_provider: str = "ollama"
    answer_model: str = "qwen3:8b"
    embedding_provider: str = "ollama"
    embedding_model: str = "nomic-embed-text"
    reranker_provider: str | None = None
    reranker_model: str | None = None
    yandex_cloud_api_url: str | None = "https://llm.api.cloud.yandex.net/v1/chat/completions"
    yandex_cloud_api_key: str | None = None
    yandex_cloud_folder_id: str | None = None
    yandex_cloud_project_id: str | None = None
    yandex_cloud_max_tokens: int = 2000
    llm_timeout_seconds: int = 120

    chunk_size: int = 1200
    chunk_overlap: int = 180
    chunk_target_tokens: int = 320
    chunk_overlap_tokens: int = 56
    retrieval_top_k: int = 8
    retrieval_fetch_k: int = 16
    minimum_context_score: float = 0.35
    minimum_context_results: int = 2
    rerank_mode: str = Field(default="mmr")
    mmr_lambda: float = 0.65
    hybrid_alpha: float = 0.75
    lexical_boost_weight: float = 0.25
    upload_poll_interval_ms: int = 2000

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def log_level_value(self) -> int:
        return getattr(logging, self.log_level.upper(), logging.INFO)


@lru_cache
def get_settings() -> Settings:
    return Settings()
