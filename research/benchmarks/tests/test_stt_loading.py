"""CPU tests for the STT loading paths that failed on Colab (no model download needed)."""

import sys
import textwrap

import numpy as np
import pytest

from miva_bench import stt_eval


def _write_wav(path, sr=16000, secs=0.5):
    import soundfile as sf

    t = np.arange(int(sr * secs)) / sr
    sf.write(path, (0.3 * np.sin(2 * np.pi * 220 * t)).astype(np.float32), sr)


def test_hf_dataset_audio_is_decoded_without_datasets_decoder(tmp_path):
    datasets = pytest.importorskip("datasets")
    paths = []
    for i in range(3):
        p = tmp_path / f"{i}.wav"
        _write_wav(p, sr=8000 if i == 0 else 16000)
        paths.append(str(p))
    ds = datasets.Dataset.from_dict({"audio_filepath": paths, "text": ["एक", "दो", "तीन"]})
    ds = ds.cast_column("audio_filepath", datasets.Audio()).to_iterable_dataset()
    got = list(stt_eval.iter_hf_dataset(ds, n=2))
    assert [g[3] for g in got] == ["एक", "दो"]
    assert got[0][2] == 8000 and got[1][2] == 16000
    assert got[1][1].dtype == np.float32 and len(got[1][1]) == 8000


FAKE_MODEL_ONNX = textwrap.dedent('''
    import os
    import onnxruntime as ort

    class IndicASRConfig:
        def __init__(self, ts_folder=None, **kw):
            self.ts_folder = ts_folder

    class IndicASRModel:
        def __init__(self, config):
            p = os.path.join(config.ts_folder, "assets", "encoder.onnx")
            self.models = {"encoder": ort.InferenceSession(p, providers=["CPUExecutionProvider"])}

        def __call__(self, wav, lang, decoder):
            return f"{lang}-{decoder}-{wav.shape[-1]}"
''')


def _fake_repo(root):
    onnx = pytest.importorskip("onnx")
    from onnx import TensorProto, helper, numpy_helper
    from onnx.external_data_helper import convert_model_to_external_data

    w = numpy_helper.from_array(np.ones((4, 4), np.float32), "pre_encode.conv.0.weight")
    g = helper.make_graph([helper.make_node("MatMul", ["x", "pre_encode.conv.0.weight"], ["y"])], "g",
                          [helper.make_tensor_value_info("x", TensorProto.FLOAT, [1, 4])],
                          [helper.make_tensor_value_info("y", TensorProto.FLOAT, [1, 4])], [w])
    m = helper.make_model(g, opset_imports=[helper.make_opsetid("", 17)])
    m.ir_version = 9
    convert_model_to_external_data(m, all_tensors_to_one_file=False, size_threshold=0)
    (root / "assets").mkdir(parents=True)
    onnx.save(m, str(root / "assets" / "encoder.onnx"))
    (root / "model_onnx.py").write_text(FAKE_MODEL_ONNX)


def test_indicconformer_loads_from_real_files_with_external_data(tmp_path, monkeypatch):
    pytest.importorskip("onnxruntime")
    try:
        import torch  # noqa: F401
    except ImportError:  # CPU-only CI box: a minimal stand-in is enough for this loader test
        import types

        class _T:
            def __init__(self, a):
                self.shape = a.shape

            def unsqueeze(self, _):
                return self

        monkeypatch.setitem(sys.modules, "torch", types.SimpleNamespace(from_numpy=_T))
    _fake_repo(tmp_path / "repo")
    monkeypatch.setattr(stt_eval, "_indicconformer_local_dir", lambda: tmp_path / "repo")
    eng = stt_eval.IndicConformer("ctc")
    assert eng.providers == ["CPUExecutionProvider"]
    assert eng(np.zeros(1600, np.float32)) == "hi-ctc-1600"


def test_hf_cache_symlink_layout_is_what_breaks_onnxruntime(tmp_path):
    """Documents the Colab failure: symlinked external data is rejected by onnxruntime >= 1.24."""
    ort = pytest.importorskip("onnxruntime")
    if sys.platform.startswith("win"):
        pytest.skip("symlinks")
    _fake_repo(tmp_path / "real")
    blobs, snap = tmp_path / "blobs", tmp_path / "snap" / "assets"
    blobs.mkdir()
    snap.mkdir(parents=True)
    for f in (tmp_path / "real" / "assets").iterdir():
        (blobs / f.name).write_bytes(f.read_bytes())
        (snap / f.name).symlink_to(blobs / f.name)
    ort.InferenceSession(str(tmp_path / "real" / "assets" / "encoder.onnx"), providers=["CPUExecutionProvider"])
    with pytest.raises(Exception, match="escapes model directory"):
        ort.InferenceSession(str(snap / "encoder.onnx"), providers=["CPUExecutionProvider"])
