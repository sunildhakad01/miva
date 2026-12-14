"""Runtime settings loaded from ``MIVA_*`` environment variables.

Defaults are safe for local development. Production refuses to start with
development-only values, so a misconfigured deploy fails loudly instead of
running with weak settings.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass

ENVIRONMENTS = ("development", "test", "production")
LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR")
DATA_REGIONS = ("in", "global")
DEV_SECRET = "dev-only-change-me"  # noqa: S105 - documented development placeholder


class SettingsError(ValueError):
    """Raised when the environment holds an invalid or unsafe configuration."""


def _parse_bool(name: str, raw: str) -> bool:
    value = raw.strip().lower()
    if value in ("1", "true", "yes", "on"):
        return True
    if value in ("0", "false", "no", "off"):
        return False
    raise SettingsError(f"{name} must be a boolean, got {raw!r}")


@dataclass(frozen=True)
class Settings:
    env: str = "development"
    log_level: str = "INFO"
    database_url: str = "postgresql://miva:miva@localhost:5432/miva"
    redis_url: str = "redis://localhost:6379/0"
    data_region: str = "in"
    # Recordings are off by default (master prompt, Section 8).
    recordings_enabled: bool = False
    secret_key: str = DEV_SECRET

    @classmethod
    def from_env(cls, environ: Mapping[str, str] | None = None) -> Settings:
        env = os.environ if environ is None else environ
        defaults = cls()
        settings = cls(
            env=env.get("MIVA_ENV", defaults.env).strip().lower(),
            log_level=env.get("MIVA_LOG_LEVEL", defaults.log_level).strip().upper(),
            database_url=env.get("MIVA_DATABASE_URL", defaults.database_url),
            redis_url=env.get("MIVA_REDIS_URL", defaults.redis_url),
            data_region=env.get("MIVA_DATA_REGION", defaults.data_region).strip().lower(),
            recordings_enabled=_parse_bool(
                "MIVA_RECORDINGS_ENABLED", env.get("MIVA_RECORDINGS_ENABLED", "false")
            ),
            secret_key=env.get("MIVA_SECRET_KEY", defaults.secret_key),
        )
        settings.validate()
        return settings

    @property
    def is_production(self) -> bool:
        return self.env == "production"

    def validate(self) -> None:
        if self.env not in ENVIRONMENTS:
            raise SettingsError(f"MIVA_ENV must be one of {ENVIRONMENTS}, got {self.env!r}")
        if self.log_level not in LOG_LEVELS:
            raise SettingsError(
                f"MIVA_LOG_LEVEL must be one of {LOG_LEVELS}, got {self.log_level!r}"
            )
        if self.data_region not in DATA_REGIONS:
            raise SettingsError(
                f"MIVA_DATA_REGION must be one of {DATA_REGIONS}, got {self.data_region!r}"
            )
        if self.is_production:
            if self.secret_key == DEV_SECRET or len(self.secret_key) < 32:
                raise SettingsError(
                    "MIVA_SECRET_KEY must be set to a random value of at least 32 characters "
                    "in production"
                )
            if self.log_level == "DEBUG":
                raise SettingsError("DEBUG logging is not allowed in production (PII risk)")
