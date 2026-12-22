import ast
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _cells(nb):
    return ["".join(c["source"]) for c in json.loads(nb.read_text(encoding="utf-8"))["cells"] if c["cell_type"] == "code"]


def test_requirement_files_referenced_by_notebooks_exist():
    for nb in (ROOT / "notebooks").glob("*.ipynb"):
        for src in _cells(nb):
            for req in re.findall(r"-r (\S+\.txt)", src):
                assert (ROOT / req).exists(), f"{nb.name} references missing {req}"


def test_python_parts_of_cells_compile():
    for nb in (ROOT / "notebooks").glob("*.ipynb"):
        for src in _cells(nb):
            py = "\n".join(ln[: len(ln) - len(ln.lstrip())] + "pass" if ln.lstrip().startswith("!") else ln
                           for ln in src.splitlines())
            ast.parse(py)


def test_no_python_version_restricted_packages():
    # kokoro (PyTorch) and onnxruntime-gpu==1.20.1 have no Python 3.13 wheels; Colab runs 3.13.
    for req in ROOT.glob("requirements-*.txt"):
        text = req.read_text()
        assert not re.search(r"^kokoro==", text, re.M), req.name
        assert "onnxruntime-gpu==1.20.1" not in text, req.name
