import json

from miva_bench.llm_eval import load_scenarios, run


class EchoExpectedBackend:
    """Stub that answers each scenario exactly as expected, to test the runner end to end."""

    def __init__(self, scenarios):
        self.by_msgs = {json.dumps(s["messages"], ensure_ascii=False): s for s in scenarios}

    def generate(self, messages):
        sc = self.by_msgs.get(json.dumps(messages[1:], ensure_ascii=False))
        if sc is None:  # warm-up turn
            return '{"say": "नमस्ते", "action": null}', 0.01, 0.02, 3
        e = sc["expect"]
        say = (e.get("say_must_any") or ["ठीक है"])[0]
        action = None
        if e.get("tool"):
            args = {}
            for k, rule in (e.get("args") or {}).items():
                if isinstance(rule, dict):
                    args[k] = rule.get("any_of", [None])[0] or rule.get("contains") or "x"
                else:
                    args[k] = rule
            action = {"tool": e["tool"], "args": args}
        return json.dumps({"say": say, "action": action}, ensure_ascii=False), 0.01, 0.02, 5


def test_runner_writes_results_and_all_pass(tmp_path):
    sc = load_scenarios()
    s = run(EchoExpectedBackend(sc), sc, tmp_path, "stub")
    assert s["pass"] == 1.0 and s["scenarios"] == len(sc)
    assert (tmp_path / "stub_summary.json").exists()
    assert len((tmp_path / "stub_turns.jsonl").read_text(encoding="utf-8").splitlines()) == len(sc)
