"""Configuration de l'application, lue depuis l'environnement et le fichier .env.

Une seule instance, obtenue via `get_settings()` (mise en cache) et injectée là où
elle est nécessaire : aucun singleton global au niveau des modules.
"""

from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, PositiveFloat, PositiveInt, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/src/orientai/core/config.py -> racine du dépôt
REPO_ROOT = Path(__file__).resolve().parents[4]
ENV_FILE = REPO_ROOT / ".env"
_DEV_SECRET = "change-me-in-dev-only-never-in-production"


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
    secret_key: SecretStr = SecretStr(_DEV_SECRET)  # signe les jetons d'accès
    jwt_algorithm: Literal["HS256"] = "HS256"
    access_token_minutes: PositiveInt = 15  # jeton d'accès court, gardé en mémoire côté client
    refresh_token_days: PositiveInt = 30  # jeton de rafraîchissement en cookie httpOnly
    refresh_cookie_name: str = "orientai_refresh"

    # --- Agent IA ---
    # Construit au démarrage de l'API (embeddings, Qdrant, LLM). Désactivé dans les tests.
    agent_enabled: bool = True

    # --- LLM (Qwen derrière une interface LLMClient) ---
    llm_provider: Literal["ollama", "openai_compatible"] = "ollama"
    llm_base_url: str = "http://localhost:11434"
    # Variante Instruct (sans raisonnement « thinking ») : tient dans 4 Go de VRAM en dev.
    # Un modèle plus gros est servi par vLLM en production.
    llm_model: str = "qwen3:4b-instruct"
    llm_api_key: SecretStr | None = None  # vLLM / Azure en production
    # Délai de lecture : sur un petit GPU (4 Go), lire un prompt de ~4 000 tokens prend
    # 40 à 60 s, davantage si une autre requête est en cours.
    llm_timeout_seconds: PositiveFloat = 300
    llm_temperature: float = 0.3
    llm_history_turns: PositiveInt = 6  # derniers échanges transmis au LLM
    # Fenêtre de contexte demandée à Ollama (défaut Ollama : 4096, trop court pour
    # consignes + 5 passages : il tronquerait alors le début du prompt, donc les consignes).
    llm_context_window: PositiveInt = 8192
    llm_keep_alive: str = "30m"  # durée de maintien du modèle en mémoire (Ollama)

    # --- Embeddings & base vectorielle ---
    embedding_model: str = "BAAI/bge-m3"
    embedding_device: str | None = None  # None = choix automatique (cpu/cuda)
    embedding_cache_dir: str | None = None  # dossier du cache Hugging Face (défaut : ~/.cache)
    qdrant_url: str = "http://localhost:6333"
    # Mode embarqué (dossier local, sans serveur) : pratique en dev sans Docker, un seul processus.
    qdrant_path: str | None = None
    qdrant_api_key: SecretStr | None = None
    qdrant_collection: str = "orientai_kb"  # alias pointant vers la collection active

    # --- RAG ---
    knowledge_base_path: str = "knowledge_base"
    chunk_size: PositiveInt = 1800  # en caractères
    chunk_overlap: int = 200
    retrieval_top_k: PositiveInt = 5
    retrieval_min_score: float = 0.35

    # --- Outils ---
    exchange_rate_api_url: str = "https://open.er-api.com/v6/latest/{base}"
    exchange_rate_cache_seconds: PositiveInt = 3600
    cost_of_living_path: str = "knowledge_base/datasets/cost_of_living.json"

    # --- Catalogue ---
    catalog_dataset_path: str = "knowledge_base/datasets/catalog"
    opportunities_dataset_path: str = "knowledge_base/datasets/opportunities"
    catalog_stale_after_days: PositiveInt = 365  # au-delà : fiche signalée « à vérifier »
    freshness_warning_days: PositiveInt = 60  # back-office : « bientôt à vérifier »

    # --- E-mails ---
    # Sans hôte SMTP, les e-mails sont seulement écrits dans le journal.
    # En dev : Mailpit (docker compose), SMTP sur 1025, interface sur http://localhost:8025.
    smtp_host: str | None = None
    smtp_port: PositiveInt = 1025
    smtp_username: str | None = None
    smtp_password: SecretStr | None = None
    smtp_starttls: bool = False  # STARTTLS (port 587)
    smtp_use_tls: bool = False  # TLS implicite (port 465)
    mail_from: str = "OrientAI <no-reply@orientai.local>"
    app_base_url: str = "http://localhost:5173"  # liens contenus dans les e-mails

    # --- Tâches planifiées ---
    # Un seul processus doit les exécuter : désactiver sur les autres instances / workers.
    scheduler_enabled: bool = True
    scheduler_timezone: str = "Africa/Niamey"
    reminders_hour: Annotated[int, Field(ge=0, le=23)] = 7  # rappels d'échéance quotidiens
    email_digest_minutes: PositiveInt = 15  # fréquence d'envoi des notifications par e-mail
    # Laisse le temps de lire la notification dans l'application avant de l'envoyer.
    email_min_age_minutes: int = 10

    # --- Guardrails ---
    guardrails_enabled: bool = True
    scope_enabled: bool = True
    scope_threshold: float = -0.05
    injection_enabled: bool = True
    pii_masking_enabled: bool = True
    pii_mask_passages: bool = False  # corpus curé : contacts officiels utiles
    pii_mask_handles: bool = False

    @model_validator(mode="after")
    def _production_requires_real_secret(self) -> "Settings":
        secret = self.secret_key.get_secret_value()
        if self.is_production and (secret in (_DEV_SECRET, "change-me") or len(secret) < 32):
            raise ValueError("SECRET_KEY doit être un secret fort (≥ 32 caractères) en production")
        return self

    @property
    def knowledge_base_dir(self) -> Path:
        return resolve_path(self.knowledge_base_path)

    @property
    def catalog_dataset_dir(self) -> Path:
        return resolve_path(self.catalog_dataset_path)

    @property
    def opportunities_dataset_dir(self) -> Path:
        return resolve_path(self.opportunities_dataset_path)

    @property
    def cost_of_living_file(self) -> Path:
        return resolve_path(self.cost_of_living_path)

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def secure_cookies(self) -> bool:
        """Cookies réservés à HTTPS en production."""
        return self.is_production


@lru_cache
def get_settings() -> Settings:
    """Retourne l'instance unique des paramètres."""
    return Settings()
