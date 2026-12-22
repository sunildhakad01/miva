import datetime as dt

import pytest

from miva_bench.dates import add_date_list, date_list
from miva_bench.llm_eval import DATA, PROMPT_TODAY, SYSTEM_PROMPT, load_scenarios, run
from test_llm_run import EchoExpectedBackend


def test_prompt_today_matches_prompt_text():
    assert f"Today is {PROMPT_TODAY:%A}, {PROMPT_TODAY.day} {PROMPT_TODAY:%B %Y}." in SYSTEM_PROMPT


def test_date_list_lines():
    lines = date_list(dt.date(2026, 12, 15)).splitlines()
    assert len(lines) == 14
    assert lines[0].startswith("2026-12-15 = Tuesday") and "today" in lines[0]
    assert lines[2].startswith("2026-12-17 = Thursday") and "parson" in lines[2]
    assert "2026-12-19 = Saturday / शनिवार, this week" in lines
    assert "2026-12-21 = Monday / सोमवार, next week" in lines


def test_date_list_crosses_year_end_and_starts_new_week_on_monday():
    lines = date_list(dt.date(2026, 12, 27), 6).splitlines()
    assert lines[0].startswith("2026-12-27 = Sunday") and lines[0].endswith("this week")
    assert "next week" in lines[1]
    assert lines[5].startswith("2027-01-01 = Friday")


def test_add_date_list_keeps_rules_and_rejects_unknown_prompt():
    p = add_date_list(SYSTEM_PROMPT, PROMPT_TODAY)
    assert p.index("2026-12-28") < p.index("Rules:") and p.endswith(SYSTEM_PROMPT[-200:])
    with pytest.raises(ValueError):
        add_date_list("no rules here", PROMPT_TODAY)


def test_date_scenarios_run_end_to_end(tmp_path):
    sc = load_scenarios(DATA / "llm_date_scenarios.json")
    s = run(EchoExpectedBackend(sc), sc, tmp_path, "dates", add_date_list(SYSTEM_PROMPT, PROMPT_TODAY))
    assert s["pass"] == 1.0 and s["date_list"] is True
