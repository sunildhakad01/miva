import json

from miva_bench.llm_eval import load_scenarios
from miva_bench.llm_scoring import extract_json, score_turn, summarize


def test_extract_json_handles_think_and_fences():
    raw = '<think>hmm {not json}</think>```json\n{"say": "ठीक है", "action": null}\n```'
    assert extract_json(raw) == {"say": "ठीक है", "action": None}


def test_extract_json_with_braces_inside_strings():
    assert extract_json('x {"say": "a } b", "action": null} y')["say"] == "a } b"


def test_correct_tool_call_passes():
    out = json.dumps({"say": "एक पल", "action": {"tool": "cancel_appointment", "args": {"booking_id": "b5521"}}})
    r = score_turn(out, {"tool": "cancel_appointment", "args": {"booking_id": "B5521"}})
    assert r["pass"]


def test_false_confirmation_fails():
    out = json.dumps({"say": "आपका अपॉइंटमेंट बुक हो गया है", "action": None}, ensure_ascii=False)
    r = score_turn(out, {"tool": None, "say_must_not": ["बुक हो गया"]})
    assert not r["pass"] and r["say_violations"]


def test_latin_phrases_match_whole_words_only():
    out = json.dumps({"say": "Main aapki madad karungi", "action": None})
    assert not score_turn(out, {"tool": None, "say_must_any": ["AI"]})["pass"]
    out = json.dumps({"say": "Main ek AI assistant hoon", "action": None})
    assert score_turn(out, {"tool": None, "say_must_any": ["AI"]})["pass"]


def test_wrong_tool_and_bad_json():
    assert not score_turn('{"say": "x", "action": {"tool": "get_slots"}}', {"tool": "search_doctors"})["pass"]
    assert not score_turn("not json", {"tool": None})["json_ok"]


def test_any_of_and_present_rules():
    out = json.dumps({"say": "x", "action": {"tool": "transfer_to_human", "args": {"reason": "emergency"}}})
    assert score_turn(out, {"tool": "transfer_to_human", "args": {"reason": {"present": True}}})["pass"]
    out = json.dumps({"say": "x", "action": {"tool": "search_doctors", "args": {"specialty": "Ortho"}}})
    assert score_turn(out, {"tool": "search_doctors", "args": {"specialty": {"any_of": ["ortho"]}}})["pass"]


def test_summary():
    s = summarize([{"pass": True, "json_ok": True}, {"pass": False, "json_ok": True, "say_violations": ["x"]}])
    assert s["pass"] == 0.5 and s["false_confirmations"] == 1


def test_scenario_file_is_well_formed():
    sc = load_scenarios()
    assert len(sc) >= 20
    assert len({s["id"] for s in sc}) == len(sc)
    for s in sc:
        assert s["messages"] and s["messages"][-1]["role"] == "user"
        assert "tool" in s["expect"]
