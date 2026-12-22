from miva_bench.text_norm import cer, corpus_rates, error_counts, normalize, wer


def test_normalize_removes_danda_and_case():
    assert normalize("नमस्ते,  Doctor।") == "नमस्ते doctor"


def test_strip_nukta_is_lenient():
    assert wer("ज़रूर", "जरूर") == 1.0
    assert wer("ज़रूर", "जरूर", strip_nukta=True) == 0.0


def test_wer_counts_sub_ins_del():
    assert wer("कल सुबह दस बजे", "कल सुबह बजे") == 0.25          # one deletion
    assert wer("a b c", "a x c d") == 2 / 3                       # one sub + one insertion


def test_cer_ignores_spaces():
    assert cer("ab cd", "abcd") == 0.0


def test_corpus_rates_are_pooled_not_averaged():
    c = [error_counts("a", "b"), error_counts("a b c d", "a b c d")]
    assert corpus_rates(c)["wer"] == 1 / 5
