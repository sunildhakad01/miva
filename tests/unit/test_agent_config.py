from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from miva_orchestrator.agent_config import AgentConfig, load

TEMPLATE = Path(__file__).resolve().parents[2] / "verticals/healthcare/templates"
BASE = {
    "tenant_id": "t",
    "agent_name": "Asha",
    "organisation": "Org",
    "greeting_hi": "नमस्ते, मैं एआई सहायक हूँ।",
    "greeting_en": "Hi, I'm an AI assistant.",
    "escalation_number": "+910000000000",
}


def test_template_loads() -> None:
    cfg = load(TEMPLATE / "medivault-demo.agent.json")
    assert cfg.voice.voice == "hf_alpha" and not cfg.recordings_enabled


def test_greeting_without_ai_disclosure_is_rejected() -> None:
    with pytest.raises(ValidationError, match="AI assistant"):
        AgentConfig.model_validate({**BASE, "greeting_en": "Hi, this is Asha from the clinic."})


def test_recordings_need_caller_notice() -> None:
    with pytest.raises(ValidationError, match="notice"):
        AgentConfig.model_validate({**BASE, "recordings_enabled": True})
    cfg = AgentConfig.model_validate(
        {
            **BASE,
            "recordings_enabled": True,
            "recording_notice_hi": "यह कॉल रिकॉर्ड हो रही है।",
            "recording_notice_en": "This call is recorded.",
        }
    )
    assert cfg.greeting("en").endswith("This call is recorded.")
