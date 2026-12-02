"""Application configuration.

All settings are loaded from environment variables (optionally a local .env
file). R2 credentials MUST stay server-side and are never exposed to the
browser.  The AI engine runs entirely locally — no external API keys needed.
"""
from __future__ import annotations

import os
from functools import lru_cache
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env" if os.path.isfile(".env") else None,
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # ---- Service -----------------------------------------------------------
    app_name: str = "SAHPRA Regulatory Intelligence API"
    app_version: str = "3.1.0"
    environment: str = Field(default="development")
    api_prefix: str = "/api"
    log_level: str = Field(default="INFO")

    # CORS: comma-separated list of allowed origins for the Vite frontend.
    cors_origins: str = Field(default="http://localhost:5173,http://127.0.0.1:5173,https://*.vercel.app")

    # ---- Local AI Engine ---------------------------------------------------
    ai_model_name: str = Field(default="SAHPRA-RAG-Engine-v1.0", alias="AI_MODEL_NAME")

    # ---- Cloudflare R2 (S3-compatible) ------------------------------------
    r2_endpoint: str = Field(default="", alias="R2_ENDPOINT")
    r2_access_key_id: str = Field(default="", alias="R2_ACCESS_KEY_ID")
    r2_secret_access_key: str = Field(default="", alias="R2_SECRET_ACCESS_KEY")
    r2_bucket: str = Field(default="", alias="R2_BUCKET")
    r2_region: str = Field(default="auto", alias="R2_REGION")

    # ---- Retrieval / indexing ---------------------------------------------
    data_dir: str = Field(default=os.environ.get("DATA_DIR", "./data"), alias="DATA_DIR")
    chunk_size: int = Field(default=1200, alias="CHUNK_SIZE")
    chunk_overlap: int = Field(default=200, alias="CHUNK_OVERLAP")
    top_k: int = Field(default=10, alias="TOP_K")
    max_upload_mb: int = Field(default=500, alias="MAX_UPLOAD_MB")

    # Limits applied when ingesting a ZIP archive from R2.
    zip_max_entries: int = Field(default=10000, alias="ZIP_MAX_ENTRIES")
    zip_max_entry_mb: int = Field(default=500, alias="ZIP_MAX_ENTRY_MB")
    zip_max_total_mb: int = Field(default=10240, alias="ZIP_MAX_TOTAL_MB")

    # ---- Auth (Firebase, optional) ----------------------------------------
    # When false the API is open (useful for local development). Set to true in
    # production to require a valid Firebase ID token on every request.
    require_auth: bool = Field(default=False, alias="REQUIRE_AUTH")
    firebase_project_id: str = Field(default="", alias="FIREBASE_PROJECT_ID")

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def supported_extensions(self) -> set[str]:
        return {".pdf", ".docx", ".txt", ".md", ".csv", ".json", ".xml"}


@lru_cache
def get_settings() -> Settings:
    return Settings()
