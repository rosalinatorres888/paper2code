"""Every credential failure mode must say which one it is.

A message that tells you to do something you already did is worse than no
message — it sends you to fix the wrong thing.
"""
import pytest

from app.config import Settings

LONG = "x" * 80


def _check(key: str):
    Settings(anthropic_api_key=key).validate_key()


def test_placeholder_names_itself_and_does_not_say_copy_the_file():
    with pytest.raises(RuntimeError) as e:
        _check("sk-ant-api03-REPLACE_ME")
    msg = str(e.value)
    assert "placeholder" in msg
    assert "console.anthropic.com" in msg
    # the old message sent you to re-do a step you'd already done
    assert "cp .env.example" not in msg


def test_admin_key_is_refused_and_explains_the_blast_radius():
    with pytest.raises(RuntimeError) as e:
        _check("sk-ant-admin01-" + LONG)
    msg = str(e.value)
    assert "ADMIN key" in msg
    assert "revoke" in msg


def test_empty_key_is_distinct_from_placeholder():
    with pytest.raises(RuntimeError, match="empty"):
        _check("")


def test_malformed_key_reports_length_without_echoing_the_value():
    secret = "sk-ant-api03-shortbutwrong"
    with pytest.raises(RuntimeError) as e:
        _check(secret)
    msg = str(e.value)
    assert "does not look like" in msg
    assert str(len(secret)) in msg
    assert secret not in msg, "a malformed key must not be echoed in full"


def test_whitespace_only_key_is_treated_as_empty():
    with pytest.raises(RuntimeError, match="empty|No .env"):
        _check("   ")


def test_real_looking_workspace_key_passes():
    _check("sk-ant-api03-" + LONG)


def test_origins_are_split_and_stripped():
    s = Settings(anthropic_api_key="sk-ant-api03-" + LONG,
                 allowed_origins="http://a.test , http://b.test,")
    assert s.origins == ["http://a.test", "http://b.test"]
