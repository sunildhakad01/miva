"""Per-tenant agent configuration (no code changes per customer).

Validation enforces the non-negotiables: the greeting discloses that the caller is talking to
an AI, recordings are off unless the tenant turns them on with a caller notice, and an
escalation target exists for emergencies.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from miva_orchestrator.guards import has_ai_disclosure


class VoiceConfig(BaseModel):
    tts_engine: Literal["kokoro", "indic_parler", "fake"] = "kokoro"
    voice: str = "hf_alpha"
    speed: float = Field(default=1.0, ge=0.7, le=1.3)


class AgentConfig(BaseModel):
    tenant_id: str
    agent_name: str = Field(min_length=1, max_length=40)
    organisation: str
    default_language: Literal["hi", "en"] = "hi"
    greeting_hi: str
    greeting_en: str
    voice: VoiceConfig = VoiceConfig()
    escalation_number: str = Field(description="E.164 or SIP URI for warm transfer")
    recordings_enabled: bool = False
    recording_notice_hi: str | None = None
    recording_notice_en: str | None = None
    max_misunderstandings: int = Field(default=3, ge=1, le=6)
    pronunciations: dict[str, str] = Field(default_factory=dict)

    @field_validator("greeting_hi", "greeting_en")
    @classmethod
    def _must_disclose_ai(cls, v: str) -> str:
        if not has_ai_disclosure(v):
            raise ValueError("greeting must say the caller is speaking with an AI assistant")
        return v

    @model_validator(mode="after")
    def _recording_needs_notice(self) -> AgentConfig:
        if self.recordings_enabled and not (self.recording_notice_hi and self.recording_notice_en):
            raise ValueError("recordings need a caller notice in every greeting language")
        return self

    def greeting(self, lang: str) -> str:
        text = self.greeting_hi if lang == "hi" else self.greeting_en
        if self.recordings_enabled:
            notice = self.recording_notice_hi if lang == "hi" else self.recording_notice_en
            text = f"{text} {notice}"
        return text


def load(path: Path) -> AgentConfig:
    return AgentConfig.model_validate(json.loads(path.read_text("utf-8")))
