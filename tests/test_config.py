import pytest

from app.config import Settings


def test_admin_key_is_refused():
    """An admin key can create and revoke API keys. It must never be used here."""
    s = Settings(anthropic_api_key="sk-ant-admin01-" + "x" * 80)
    with pytest.raises(RuntimeError, match="ADMIN key"):
        s.validate_key()


def test_placeholder_key_is_refused():
    s = Settings(anthropic_api_key="sk-ant-api03-REPLACE_ME")
    with pytest.raises(RuntimeError, match="unset"):
        s.validate_key()


def test_workspace_key_is_accepted():
    Settings(anthropic_api_key="sk-ant-api03-" + "x" * 80).validate_key()


def test_origins_are_split_and_stripped():
    s = Settings(anthropic_api_key="sk-ant-api03-" + "x" * 80,
                 allowed_origins="http://a.test , http://b.test,")
    assert s.origins == ["http://a.test", "http://b.test"]
