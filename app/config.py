"""Configuration for the Referral Engine backend (RE-001).

This file defines how the service reads its settings from environment
variables. It has one class and one function. Settings is a pydantic-settings
model holding the database URL, the secret used to verify signed session
tokens, the public base URL that referral links are built on, and the session
cookie name; its validators reject a short session secret and a base URL that
is not HTTPS (plain HTTP is accepted only for localhost during development),
so a misconfigured service fails at start-up instead of handing out weak
tokens or insecure links. get_settings() builds the Settings object once and
caches it for the process.
"""

from functools import lru_cache
from urllib.parse import urlsplit

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

MIN_SESSION_SECRET_LENGTH = 32
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="REFERRAL_", extra="ignore")

    database_url: str
    session_secret: str
    referral_link_base_url: str
    session_cookie_name: str = "session"

    @field_validator("session_secret")
    @classmethod
    def _secret_is_long_enough(cls, value: str) -> str:
        if len(value) < MIN_SESSION_SECRET_LENGTH:
            raise ValueError(
                f"session secret must be at least {MIN_SESSION_SECRET_LENGTH} characters"
            )
        return value

    @field_validator("referral_link_base_url")
    @classmethod
    def _base_url_is_safe(cls, value: str) -> str:
        parts = urlsplit(value)
        if not parts.hostname or parts.query or parts.fragment:
            raise ValueError("referral link base URL must be an absolute URL without query or fragment")
        if parts.scheme != "https" and not (
            parts.scheme == "http" and parts.hostname in LOCAL_HOSTS
        ):
            raise ValueError("referral link base URL must use https")
        return value.rstrip("/")


@lru_cache
def get_settings() -> Settings:
    return Settings()
