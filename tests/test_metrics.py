import numpy as np
import pytest

from htr_distill.metrics import (
    LineStats,
    Normalizer,
    align,
    bootstrap_ci,
    edit_distance,
    evaluate,
    paired_bootstrap,
)


@pytest.mark.parametrize(
    "a,b,d",
    [("", "", 0), ("abc", "", 3), ("", "abc", 3), ("kitten", "sitting", 3), ("flaw", "lawn", 2)],
)
def test_edit_distance(a, b, d):
    assert edit_distance(a, b) == d
    assert sum(op != "=" for op, _, _ in align(a, b)) == d


def test_align_ops():
    ops = [op for op, _, _ in align("abc", "abxc")]
    assert ops == ["=", "=", "I", "="]
    ops = [op for op, _, _ in align("abc", "ac")]
    assert ops == ["=", "D", "="]


def test_line_stats_and_corrections():
    lex = {"le", "chat", "chien", "dort"}
    # "chaf" is not a word, the hypothesis "corrects" it to "chien"
    s = LineStats.compute("le chaf dort", "le chien dort", lex)
    assert s.ref_words == 3 and s.word_errors == 1 and s.corrections == 1
    # a plain misreading into a non-word is not a correction
    s = LineStats.compute("le chat dort", "le chut dort", lex)
    assert s.corrections == 0
    s = LineStats.compute("le chat", "le chat noir", lex)
    assert s.word_ins == 1 and s.char_ins == 5


def test_normalizer():
    n = Normalizer()
    assert n("L'Assurance,  n° 3.") == "l assurance n 3"
    assert Normalizer(strip_accents=True)("Déménagement à") == "demenagement a"
    assert Normalizer(abbreviations=(("d°", "dito"),))("d° Jeannine") == "dito jeannine"


def test_corpus_cer_is_weighted_by_length():
    rep, _ = evaluate(["aaaa", "b"], ["aaaa", "c"], n_boot=50)
    assert rep.cer == pytest.approx(1 / 5)
    assert rep.wer == pytest.approx(1 / 2)


def test_bootstrap_ci_contains_point():
    rng = np.random.default_rng(1)
    den = rng.integers(20, 80, 300)
    num = rng.binomial(den, 0.08)
    lo, hi = bootstrap_ci(num, den, n_boot=500)
    assert lo < num.sum() / den.sum() < hi


def test_paired_bootstrap_detects_difference():
    rng = np.random.default_rng(2)
    den = rng.integers(20, 80, 400)
    a = rng.binomial(den, 0.10)
    b = rng.binomial(den, 0.05)
    res = paired_bootstrap(a, b, den, n_boot=2000)
    assert res["diff"] > 0 and res["ci_low"] > 0 and res["p_value"] < 0.01
    same = paired_bootstrap(a, a, den, n_boot=200)
    assert same["diff"] == 0 and same["p_value"] == 1.0


def test_error_typology():
    from htr_distill.errors import classify, typology

    assert classify("Paris", "paris", 1) == "case"
    assert classify("deja", "déjà", 1) == "accent"
    assert classify("METZ,", "METZ", 1) == "punct"
    assert classify("d°", "dito", 0) == "abbrev_expanded"
    assert classify("Decroix", "Delacroix", 1) == "proper_noun"
    assert classify("chaf", "chien", 1, {"chien"}) == "modernised"
    counts, _, n = typology(["le d° Jean dort"], ["le dito Jeanne dort bien"])
    assert n == 4
    assert counts == {"abbrev_expanded": 1, "proper_noun": 1, "insertion": 1}


def test_normalization_ladder():
    from htr_distill.normalize import Level, ladder

    assert Level("typo")("Gambetta , 57000 l’ assurance «oui»") == "Gambetta, 57000 l'assurance \"oui\""
    assert Level("nocase")("METZ") == "metz"
    assert Level("nopunct")("ch. P.") == "ch p"
    assert Level("noaccent")("Nièvre") == "nievre"
    popp = Level("raw", "popp")
    assert popp("do Jean") == "do Jean"  # raw ignores conventions
    assert Level("typo", "popp")("do Jean") == Level("typo", "popp")("d° Jean") == "d° Jean"
    assert Level("typo", "popp")("Dorothée") == "Dorothée"
    assert [n for n, _ in ladder()] == ["raw", "typo", "nocase", "nopunct", "noaccent"]
    # each level is at least as lenient as the previous one on this pair
    from htr_distill.metrics import evaluate

    ref, hyp = ["d° Jeannine 17 P f"], ["do Jeannine 17 P. F"]
    cers = [evaluate(ref, hyp, normalizer=n, n_boot=10)[0].cer for _, n in ladder("popp")]
    assert cers == sorted(cers, reverse=True) and cers[-1] == 0
    # POPP doubt marks stay separate words
    assert Level("typo")("D R ?18377") == "D R ?18377"


def test_popp_abbreviation_dots():
    from htr_distill.normalize import Level

    popp = Level("typo", "popp")
    assert popp("d° Jeanne 85 P. M. ch. empl. 21399") == popp("d° Jeanne 85 P M ch empl 21399")
    assert popp("S.P.") == popp("S P")
    assert popp("do. Marie") == popp("d° Marie")
    assert popp("16.352") == "16.352"  # numbers are left alone
    assert popp("ajusteur.") == "ajusteur."  # and so are long words
    assert Level("raw", "popp")("ch.") == "ch."
    assert Level("typo")("ch.") == "ch."


def test_digit_metrics():
    from htr_distill.errors import digit_metrics, numbers

    assert numbers("Emile 91 M ch 16.352") == numbers("Emile 91 M ch 16 352") == ["91", "16352"]
    d = digit_metrics(["Jean 85 ch 22408", "Marie 7 f"], ["Jean 85 ch. 22108", "Marle 7 12"])
    assert d["n_numbers"] == 3 and d["exact"] == pytest.approx(2 / 3)
    assert d["n_five_digit"] == 1 and d["five_digit_exact"] == 0
    assert d["extra"] == 1 and d["digit_cer"] == pytest.approx(4 / 9)


def test_rimes_conventions_and_ligatures():
    from htr_distill.normalize import Level

    t = Level("typo", "rimes")
    assert t("par ¤{conséquence/conséquent¤{, je") == "par conséquence, je"
    assert t("¤Ayant¤ marché") == "Ayant marché"
    assert t("cœur") == "coeur"
    assert Level("typo", "popp")("'' Madeleine") == Level("typo", "popp")("d° Madeleine")
