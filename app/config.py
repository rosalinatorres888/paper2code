"""Settings. The API key is read from the environment and never leaves the server."""
import re
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PLACEHOLDER = "sk-ant-api03-REPLACE_ME"
KEY_SHAPE = re.compile(r"sk-ant-[a-z0-9]+-[A-Za-z0-9_\-]{60,}")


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
        """Fail loudly, and say which of the failure modes actually happened.

        "Copy .env.example to .env" is useless advice to someone who already
        did that — the placeholder case needs its own message.
        """
        env_file = Path(".env")
        k = (self.anthropic_api_key or "").strip()

        if not k:
            if not env_file.exists():
                raise RuntimeError(
                    "No .env file found and ANTHROPIC_API_KEY is unset.\n"
                    "  Fix: cp .env.example .env   then put your key in it."
                )
            raise RuntimeError(
                "ANTHROPIC_API_KEY is empty in .env.\n"
                "  Fix: set ANTHROPIC_API_KEY=sk-ant-api03-... in .env"
            )

        if k.endswith("REPLACE_ME") or k == PLACEHOLDER:
            raise RuntimeError(
                "Your .env still contains the placeholder key, not a real one.\n"
                f"  It currently reads: ANTHROPIC_API_KEY={k}\n"
                "  Fix: open .env and replace that whole value with your key from\n"
                "       https://console.anthropic.com/settings/keys"
            )

        if k.startswith("sk-ant-admin"):
            raise RuntimeError(
                "That is an ADMIN key (sk-ant-admin...), which this app refuses.\n"
                "  Admin keys manage your organization — they can create and revoke\n"
                "  API keys — so a leaked one is far worse than a leaked usage key.\n"
                "  Fix: create a workspace key (sk-ant-api03-...) and use that instead."
            )

        if not KEY_SHAPE.fullmatch(k):
            raise RuntimeError(
                f"ANTHROPIC_API_KEY does not look like an Anthropic key "
                f"(length {len(k)}, starts with {k[:12]!r}).\n"
                "  Expected: sk-ant-api03- followed by a long token.\n"
                "  Check for a stray quote, a trailing space, or a truncated paste."
            )


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    s.validate_key()
    return s
