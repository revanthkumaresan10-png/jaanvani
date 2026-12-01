"""Application configuration with clean Zero-Key fallback reporting."""

from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings loaded from environment variables or optional .env file."""

    app_name: str = "JanVaani"
    app_version: str = "0.1.0"
    app_env: str = "development"
    database_path: str = "./data/janvaani.db"

    gemini_api_key: str = ""
    sarvam_api_key: str = ""
    groq_api_key: str = ""
    wispr_api_key: str = ""
    wispr_mcp_url: str = "https://api.wisprflow.ai/connect/mcp"

    cloudflare_account_id: str = ""
    cloudflare_d1_database_id: str = ""
    cloudflare_api_token: str = ""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @staticmethod
    def _is_set(val: str) -> bool:
        return bool(val and val.strip())

    def provider_status(self) -> dict[str, str]:
        """Return explicit status for every external provider (never exposes keys)."""
        return {
            "gemini": "configured (gemini-3.8-flash)" if self._is_set(self.gemini_api_key) else "key not set",
            "sarvam": "configured (saaras:v4 / bulbul:v4-flash)" if self._is_set(self.sarvam_api_key) else "key not set",
            "groq": "configured (whisper-large-v3-turbo)" if self._is_set(self.groq_api_key) else "key not set",
            "wispr_api": "configured" if self._is_set(self.wispr_api_key) else "key not set",
            "wispr_dictation": "ready (desktop/browser hotkey bar)",
            "wispr_mcp": f"ready ({self.wispr_mcp_url})",
            "cloudflare_d1": (
                "configured (Cloudflare D1)"
                if (
                    self._is_set(self.cloudflare_account_id)
                    and self._is_set(self.cloudflare_d1_database_id)
                    and self._is_set(self.cloudflare_api_token)
                )
                else "key not set"
            ),
            "edge_tts": "available (local/dev neural fallback)",
            "browser_fallback": "always ready (Web Speech + deterministic router)",
        }

    @property
    def zero_key_mode(self) -> bool:
        """True when no external LLM/STT keys are configured."""
        return not (
            self._is_set(self.gemini_api_key)
            or self._is_set(self.sarvam_api_key)
            or self._is_set(self.groq_api_key)
        )


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
