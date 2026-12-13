"""Runtime settings, read from environment variables / the .env file.

pydantic-settings maps each field to an env var of the same name
(case-insensitive), e.g. `google_api_key` <- GOOGLE_API_KEY.
Bot texts, taxonomy and prompts are NOT here: they live in backend/content/.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, PydanticBaseSettingsSource, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # --- Database (Neon). Use the *pooled* connection string with sslmode=require.
    database_url: str = ""
    # Separate Neon branch used only by the integration tests (it gets wiped!).
    test_database_url: str = ""

    # --- Google AI Studio (https://aistudio.google.com/apikey)
    google_api_key: str = ""
    # Model spec: "model" or "model:thinking_level" (minimal | low | medium | high | none).
    # Each job uses a different model on purpose: free-tier quotas are counted per model
    # (about 15 requests/minute each), so spreading the jobs multiplies the headroom.
    router_model: str = "gemini-3.5-flash-lite:minimal"  # message -> structured JSON
    safety_model: str = "gemini-3.1-flash-lite:minimal"  # crisis check
    reply_model: str = "gemini-3.1-flash-lite:minimal"  # the sentence the student reads
    # Tried in order when a job's model is rate-limited (429), overloaded (503) or fails.
    fallback_models: str = "gemini-3.5-flash-lite:minimal,gemini-3.7-flash:low"
    llm_timeout_seconds: float = 12.0

    # --- Optional last-resort fallback: any OpenAI-compatible API (OpenRouter, Cerebras...)
    backup_api_key: str = ""
    backup_base_url: str = ""
    backup_model: str = ""

    # --- Embeddings (must match the model the seed script used for kb_chunks)
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    # Kept inside the project (not %TEMP%) so the offline demo never re-downloads it.
    embedding_cache_dir: str = ".fastembed_cache"
    # Cosine distance cut-off for "relevant" KB chunks (0 = identical, 2 = opposite).
    kb_max_distance: float = 0.35

    # --- Editable content: bot texts, taxonomy, prompts
    content_dir: str = str(BACKEND_DIR / "content")

    # --- API behaviour
    frontend_origins: str = "http://localhost:3000"
    rate_limit_per_minute: int = 20
    session_ttl_hours: int = 24
    history_messages: int = 10  # FR-04

    # off: normal | record: save replies to demo_cache.json | replay: serve cached replies
    demo_mode: Literal["off", "record", "replay"] = "off"
    demo_cache_path: str = "demo_cache.json"

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ):
        def project_google_key() -> dict[str, str]:
            # A saved Windows user key can outlive a project credential rotation.
            key = dotenv_settings().get("google_api_key")
            return {"google_api_key": key} if key else {}

        return init_settings, project_google_key, env_settings, dotenv_settings, file_secret_settings

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.frontend_origins.split(",") if o.strip()]

    @property
    def fallback_model_list(self) -> list[str]:
        return [m.strip() for m in self.fallback_models.split(",") if m.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
