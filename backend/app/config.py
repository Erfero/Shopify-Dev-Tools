from pydantic_settings import BaseSettings
from pathlib import Path
from typing import Optional

# ── Model presets shared by both tools ────────────────────────────────────────
# free         → Gemma 4 31B (text+vision) — 0$/génération
# paid         → Mistral Small 3.2 (text) + Llama 4 Maverick (vision)
# paid_premium → Gemini 3.5 Flash Lite (text+vision)
# best         → Claude Sonnet 5.5 (text+vision)
MODEL_PRESETS = {
    "free": {
        "text_model": "google/gemma-4-31b-it:free",
        "vision_model": "google/gemma-4-31b-it:free",
    },
    "paid": {
        "text_model": "mistralai/mistral-small-3.2-24b-instruct",
        "vision_model": "meta-llama/llama-4-maverick",
    },
    "paid_premium": {
        "text_model": "google/gemini-3.5-flash-lite",
        "vision_model": "google/gemini-3.5-flash-lite",
    },
    "best": {
        "text_model": "anthropic/claude-sonnet-5.5",
        "vision_model": "anthropic/claude-sonnet-5.5",
    },
    # Review generator legacy presets
    "paid_budget": {
        "text_model": "meta-llama/llama-3.3-70b-instruct",
        "vision_model": "google/gemini-3.5-flash-lite",
    },
}

# Used when OpenRouter no longer serves the configured model
FALLBACK_MODEL = "google/gemini-3.5-flash-lite"

# {retired model: model used instead} — filled by services/model_watch.py
MODEL_REPLACEMENTS: dict[str, str] = {}


class Settings(BaseSettings):
    # ── Shared ──────────────────────────────────────────────────────────────
    openrouter_api_key: str = ""
    ai_preset: str = "paid_premium"
    ai_model: str = ""            # Override: if set, used for all text calls
    ai_vision_model: str = ""     # Override: if set, used for all vision calls
    use_mock: bool = False
    web_research: bool = True     # Search the web for marketing angles before writing a theme
    frontend_url: str = "http://localhost:3000"
    database_url: str = ""        # If set, uses PostgreSQL; else SQLite

    # ── Review generator specific ──────────────────────────────────────────
    imgbb_api_key: str = ""
    backend_url: str = "http://localhost:8000"

    # ── Theme customizer specific ──────────────────────────────────────────
    temp_dir: str = "./temp"
    session_ttl_seconds: int = 432000  # 5 days — matches output ZIP retention
    api_token: str = ""               # If set, all requests must include X-API-Token

    # ── Image search & generation ────────────────────────────────────────────
    pexels_api_key: str = ""        # https://www.pexels.com/api/
    unsplash_access_key: str = ""   # https://unsplash.com/oauth/applications
    together_api_key: str = ""      # https://api.together.xyz — FLUX image generation

    # ── Auth (JWT) ──────────────────────────────────────────────────────────
    jwt_secret: str = "change-me-in-production-use-a-long-random-string"
    admin_email: str = ""             # This email is auto-approved as admin on registration
    cors_origins: str = ""            # Extra allowed CORS origins, comma-separated
    google_client_id: str = ""        # Google OAuth 2.0 Client ID (from Google Cloud Console)

    # ── Email (SMTP) — optional, for approval notifications ─────────────────
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""               # Defaults to smtp_user if not set

    # ── Computed properties ─────────────────────────────────────────────────

    @property
    def text_model(self) -> str:
        """Model for text-only generation, replaced automatically when it is retired."""
        return MODEL_REPLACEMENTS.get(self.configured_text_model, self.configured_text_model)

    @property
    def vision_model(self) -> str:
        """Model for vision (image + text) generation, replaced automatically when it is retired."""
        return MODEL_REPLACEMENTS.get(self.configured_vision_model, self.configured_vision_model)

    @property
    def configured_text_model(self) -> str:
        if self.ai_model:
            return self.ai_model
        preset = MODEL_PRESETS.get(self.ai_preset, MODEL_PRESETS["free"])
        return preset["text_model"]

    @property
    def configured_vision_model(self) -> str:
        if self.ai_vision_model:
            return self.ai_vision_model
        preset = MODEL_PRESETS.get(self.ai_preset, MODEL_PRESETS["free"])
        return preset["vision_model"]

    # Legacy alias used by review generator services
    @property
    def model(self) -> str:
        return self.text_model

    # Legacy uppercase aliases used by review generator services
    @property
    def OPENROUTER_API_KEY(self) -> str:
        return self.openrouter_api_key

    @property
    def AI_PRESET(self) -> str:
        return self.ai_preset

    @property
    def AI_MODEL(self) -> Optional[str]:
        return self.ai_model or None

    @property
    def AI_VISION_MODEL(self) -> str:
        return self.vision_model

    @property
    def IMGBB_API_KEY(self) -> str:
        return self.imgbb_api_key

    @property
    def FRONTEND_URL(self) -> str:
        return self.frontend_url

    @property
    def BACKEND_URL(self) -> str:
        return self.backend_url

    @property
    def USE_MOCK(self) -> bool:
        return self.use_mock

    @property
    def temp_path(self) -> Path:
        path = Path(self.temp_dir)
        path.mkdir(parents=True, exist_ok=True)
        return path

    model_config = {"env_file": ".env"}


settings = Settings()
