"""Gateway configuration from ``MIVA_*`` environment variables."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
DEV_CONSOLE_KEY = "dev-console-key"


@dataclass(frozen=True)
class GatewayConfig:
    env: str = "development"
    appointment_api_url: str = "http://localhost:8100"
    appointment_api_token: str = "dev-token-medivault-demo"  # noqa: S105 - mock dev token
    agent_config_path: Path = REPO / "verticals/healthcare/templates/medivault-demo.agent.json"
    console_key: str = DEV_CONSOLE_KEY
    public_wss_base: str = "wss://localhost:8000"
    llm_url: str | None = None
    llm_model: str = "local"
    stt: str = "none"  # "indicconformer" | "none"
    tts: str = "none"  # "kokoro" | "none"
    indicconformer_dir: Path | None = None
    kokoro_model: Path | None = None
    kokoro_voices: Path | None = None

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> GatewayConfig:
        e = os.environ if env is None else env

        def path(name: str) -> Path | None:
            return Path(e[name]) if e.get(name) else None

        cfg = cls(
            env=e.get("MIVA_ENV", "development"),
            appointment_api_url=e.get("MIVA_APPOINTMENT_API_URL", cls.appointment_api_url),
            appointment_api_token=e.get("MIVA_APPOINTMENT_API_TOKEN", cls.appointment_api_token),
            agent_config_path=path("MIVA_AGENT_CONFIG") or cls.agent_config_path,
            console_key=e.get("MIVA_CONSOLE_KEY", DEV_CONSOLE_KEY),
            public_wss_base=e.get("MIVA_PUBLIC_WSS_BASE", cls.public_wss_base),
            llm_url=e.get("MIVA_LLM_URL") or None,
            llm_model=e.get("MIVA_LLM_MODEL", "local"),
            stt=e.get("MIVA_STT", "none"),
            tts=e.get("MIVA_TTS", "none"),
            indicconformer_dir=path("MIVA_INDICCONFORMER_DIR"),
            kokoro_model=path("MIVA_KOKORO_MODEL"),
            kokoro_voices=path("MIVA_KOKORO_VOICES"),
        )
        if cfg.env == "demo" and (cfg.console_key == DEV_CONSOLE_KEY or len(cfg.console_key) < 32):
            raise ValueError(
                "a public demo needs MIVA_CONSOLE_KEY set to a random 32+ character secret"
            )
        if cfg.env == "production":
            if cfg.console_key == DEV_CONSOLE_KEY or len(cfg.console_key) < 32:
                raise ValueError("MIVA_CONSOLE_KEY must be a random 32+ character secret")
            if cfg.appointment_api_token.startswith("dev-"):
                raise ValueError("production must not use the mock backend's dev token")
        return cfg
