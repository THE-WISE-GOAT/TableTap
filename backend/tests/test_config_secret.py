"""Production must refuse the committed development SECRET_KEY.

``settings`` is built at import time, so a rejected key fails the process at
startup instead of signing live JWTs with a public placeholder.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.core.config import DEV_SECRET_KEY, Settings


def _settings(**overrides) -> Settings:
    # _env_file=None keeps a developer's local .env out of the test.
    return Settings(_env_file=None, **overrides)


def test_development_accepts_the_placeholder() -> None:
    assert _settings(env="development").secret_key == DEV_SECRET_KEY
    assert _settings(env="dev").secret_key == DEV_SECRET_KEY


def test_testing_accepts_the_placeholder() -> None:
    assert _settings(env="test").secret_key == DEV_SECRET_KEY
    assert _settings(env="testing").secret_key == DEV_SECRET_KEY


@pytest.mark.parametrize("env", ["production", "prod", "staging"])
def test_non_development_envs_reject_the_placeholder(env: str) -> None:
    with pytest.raises(ValidationError) as raised:
        _settings(env=env, secret_key=DEV_SECRET_KEY)
    assert "SECRET_KEY" in str(raised.value)
    assert "development default" in str(raised.value)


@pytest.mark.parametrize("secret", ["", "   ", "short-key", "k" * 31])
def test_non_development_envs_reject_a_short_key(secret: str) -> None:
    with pytest.raises(ValidationError):
        _settings(env="production", secret_key=secret)


def test_production_accepts_a_long_unique_key() -> None:
    key = "a" * 32
    assert _settings(env="production", secret_key=key).secret_key == key


def test_short_key_is_fine_in_development() -> None:
    assert _settings(env="development", secret_key="short-key").secret_key == "short-key"
