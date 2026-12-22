import importlib.util
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location(
    "check_repo_hygiene", Path(__file__).parents[2] / "scripts" / "check_repo_hygiene.py"
)
assert _spec and _spec.loader
hygiene = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hygiene)


@pytest.mark.parametrize(
    "name",
    ["model.safetensors", "ckpt/model.PT", "calls/2026-12-01.wav", "voice.mp3", "llm.gguf"],
)
def test_blocks_weights_and_audio(name: str) -> None:
    assert hygiene.problems_for(Path(name), b"")


@pytest.mark.parametrize("name", [".env", ".env.local", "services/x/.env.production"])
def test_blocks_env_files(name: str) -> None:
    assert hygiene.problems_for(Path(name), b"")


def test_allows_env_example_and_source() -> None:
    assert hygiene.problems_for(Path(".env.example"), b"MIVA_ENV=development\n") == []
    assert hygiene.problems_for(Path("app/main.py"), b"print('hi')\n") == []


def test_blocks_private_keys_in_any_file() -> None:
    # Built by concatenation so this test file does not itself trip the scanner.
    marker = b"-----BEGIN RSA " + b"PRIVATE KEY-----"
    data = b"x\n" + marker + b"\nabc\n"
    assert "contains a private key" in hygiene.problems_for(Path("notes.txt"), data)


def test_blocks_oversized_files() -> None:
    data = b"0" * (hygiene.MAX_BYTES + 1)
    assert any("larger than" in p for p in hygiene.problems_for(Path("data.csv"), data))


def test_main_reports_failure(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    bad = tmp_path / "weights.onnx"
    bad.write_bytes(b"\x00")
    good = tmp_path / "ok.py"
    good.write_text("x = 1\n")
    assert hygiene.main([str(good)]) == 0
    assert hygiene.main([str(bad), str(good)]) == 1
    assert "forbidden file type" in capsys.readouterr().out
