"""Settings. The API key is read from the environment and never leaves the server."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    anthropic_api_key: str
    allowed_origins: str = "http://localhost:8000,http://127.0.0.1:8000"
    claude_model: str = "claude-opus-5"
    claude_effort: str = "xhigh"

    @property
    def origins(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]

    def validate_key(self) -> None:
        """Fail loudly at startup rather than on the first request."""
        k = self.anthropic_api_key
        if not k or k.endswith("REPLACE_ME"):
            raise RuntimeError(
                "ANTHROPIC_API_KEY is unset. Copy .env.example to .env and add a key."
            )
        if k.startswith("sk-ant-admin"):
            raise RuntimeError(
                "That is an ADMIN key. Admin keys manage your organization — they can "
                "create and revoke API keys. Use a workspace key (sk-ant-api…) here."
            )


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    s.validate_key()
    return s
