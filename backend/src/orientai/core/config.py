"""Configuration de l'application, lue depuis l'environnement et le fichier .env.

Une seule instance, obtenue via `get_settings()` (mise en cache) et injectée là où
elle est nécessaire : aucun singleton global au niveau des modules.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, PositiveFloat, PositiveInt, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/src/orientai/core/config.py -> racine du dépôt
REPO_ROOT = Path(__file__).resolve().parents[4]
ENV_FILE = REPO_ROOT / ".env"


def resolve_path(path: str | Path) -> Path:
    """Résout un chemin relatif par rapport à la racine du dépôt."""
    candidate = Path(path)
    return candidate if candidate.is_absolute() else (REPO_ROOT / candidate).resolve()


class Settings(BaseSettings):
    """Paramètres de l'application."""

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- Application ---
    app_name: str = "OrientAI"
    app_env: Literal["development", "test", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    log_json: bool = False
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173"])

    # --- Base de données ---
    database_url: str | None = None  # ex. postgresql+asyncpg://user:pass@localhost:5432/orientai

    # --- Sécurité ---
    secret_key: SecretStr = SecretStr("change-me-in-dev-only")

    # --- LLM (Qwen derrière une interface LLMClient) ---
    llm_provider: Literal["ollama", "openai_compatible"] = "ollama"
    llm_base_url: str = "http://localhost:11434"
    llm_model: str = "qwen2.5:7b-instruct"
    llm_api_key: SecretStr | None = None  # vLLM / Azure en production
    llm_timeout_seconds: PositiveFloat = 120

    # --- Embeddings & base vectorielle ---
    embedding_model: str = "BAAI/bge-m3"
    qdrant_url: str = "http://localhost:6333"
    qdrant_collection: str = "orientai_kb"

    # --- RAG ---
    knowledge_base_path: str = "knowledge_base"
    chunk_size: PositiveInt = 1024
    chunk_overlap: int = 128
    retrieval_top_k: PositiveInt = 5

    # --- Guardrails ---
    guardrails_enabled: bool = True
    scope_enabled: bool = True
    scope_method: Literal["lexical", "semantic", "hybrid"] = "hybrid"
    scope_threshold: float = -0.05
    injection_enabled: bool = True
    pii_masking_enabled: bool = True

    @property
    def knowledge_base_dir(self) -> Path:
        return resolve_path(self.knowledge_base_path)

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"


@lru_cache
def get_settings() -> Settings:
    """Retourne l'instance unique des paramètres."""
    return Settings()
