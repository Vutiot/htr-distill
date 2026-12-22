import pytest

from htr_distill.doubt import doubt_metrics, flags, name_span
from htr_distill.normalize import Level

NORM = Level("nopunct", "popp")


def test_flags_mark_one_word_per_mention():
    assert flags(["85", "p", "85"], ["85"], NORM) == [True, False, False]
    assert flags(["jean", "paul", "85"], ["Jean Paul"], NORM) == [True, True, False]
    assert flags(["jean"], ["Marie"], NORM) == [False]


def test_name_span_stops_at_the_first_number():
    assert name_span(["petit", "jean", "85", "p"]) == 2
    assert name_span(["petit", "jean"]) == 0


def test_doubt_metrics():
    refs = ["Petit Jean 85 P ch 22408", "Durand Marie 90 P"]
    hyps = ["Petit Jeau 85 P. ch. 22108", "Durand Marie 90"]
    d = doubt_metrics(refs, hyps, [["22108", "ch."], []], NORM)
    # errors: Jean, 22408 (announced), P missing from the second line (always silent)
    assert d["error_rate"] == pytest.approx(3 / 10)
    assert d["silent_rate"] == pytest.approx(2 / 10)
    assert d["flag_precision"] == pytest.approx(1 / 2)
    assert d["flag_recall"] == pytest.approx(1 / 3)
    assert d["name_error_rate"] == d["name_silent_rate"] == pytest.approx(1 / 4)
    assert d["lines_flagged"] == 1
