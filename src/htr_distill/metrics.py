"""HTR metrics: CER/WER (raw and normalised), error breakdown, "corrections", bootstrap.

Conventions
-----------
* CER and WER are corpus-level: total edit distance divided by total reference length
  (characters, spaces included, for CER; whitespace-separated tokens for WER). This is
  how PyLaia and most HTR papers report them.
* Every function works on aligned lists ``refs[i]`` / ``hyps[i]``; joining by line id is the
  caller's job (see :mod:`htr_distill.evaluate`).
* No dependency beyond the standard library and numpy, so that the same code runs in the
  main environment and in the old PyLaia environment.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable, Iterable, Sequence
from dataclasses import asdict, dataclass

import numpy as np

# --------------------------------------------------------------------------- alignment


def align(ref: Sequence, hyp: Sequence) -> list[tuple[str, int | None, int | None]]:
    """Levenshtein alignment with backtrace.

    Returns a list of operations ``(op, i, j)`` where op is one of ``"="`` (match),
    ``"S"`` (substitution), ``"D"`` (deletion: ref[i] missing from hyp) and ``"I"``
    (insertion: hyp[j] not in ref). Ties prefer substitution, then deletion, then insertion.
    """
    n, m = len(ref), len(hyp)
    # dp[i][j] = distance between ref[:i] and hyp[:j]
    dp = [list(range(m + 1))]
    for i in range(1, n + 1):
        row = [i] + [0] * m
        prev = dp[i - 1]
        ri = ref[i - 1]
        for j in range(1, m + 1):
            cost = 0 if ri == hyp[j - 1] else 1
            row[j] = min(prev[j - 1] + cost, prev[j] + 1, row[j - 1] + 1)
        dp.append(row)
    ops: list[tuple[str, int | None, int | None]] = []
    i, j = n, m
    while i > 0 or j > 0:
        if i > 0 and j > 0:
            cost = 0 if ref[i - 1] == hyp[j - 1] else 1
            if dp[i][j] == dp[i - 1][j - 1] + cost:
                ops.append(("=" if cost == 0 else "S", i - 1, j - 1))
                i, j = i - 1, j - 1
                continue
        if i > 0 and dp[i][j] == dp[i - 1][j] + 1:
            ops.append(("D", i - 1, None))
            i -= 1
        else:
            ops.append(("I", None, j - 1))
            j -= 1
    ops.reverse()
    return ops


def edit_distance(ref: Sequence, hyp: Sequence) -> int:
    """Plain Levenshtein distance (two-row DP)."""
    if len(ref) < len(hyp):
        ref, hyp = hyp, ref
    prev = list(range(len(hyp) + 1))
    for i, r in enumerate(ref, 1):
        cur = [i] + [0] * len(hyp)
        for j, h in enumerate(hyp, 1):
            cur[j] = min(prev[j - 1] + (r != h), prev[j] + 1, cur[j - 1] + 1)
        prev = cur
    return prev[-1]


# --------------------------------------------------------------------------- normalisation

_PUNCT_CATEGORIES = ("P", "S")  # Unicode punctuation and symbols (°, €, ...)


@dataclass(frozen=True)
class Normalizer:
    """Configurable text normalisation for "normalised" CER/WER.

    The default only folds case, drops punctuation and collapses whitespace. Accent
    stripping and abbreviation expansion are opt-in because they change what counts as an
    error for French archives (``a`` vs ``à``, ``d°`` vs ``dito``).
    """

    lowercase: bool = True
    strip_punct: bool = True
    strip_accents: bool = False
    abbreviations: tuple[tuple[str, str], ...] = ()

    def __call__(self, text: str) -> str:
        text = unicodedata.normalize("NFC", text)
        for short, full in self.abbreviations:
            text = re.sub(rf"(?<!\w){re.escape(short)}(?!\w)", full, text)
        if self.lowercase:
            text = text.lower()
        if self.strip_accents:
            text = "".join(
                c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn"
            )
            text = unicodedata.normalize("NFC", text)
        if self.strip_punct:
            # Apostrophes and hyphens separate words in French ("l'assurance"): turn
            # punctuation into spaces rather than deleting it, then collapse.
            text = "".join(" " if unicodedata.category(c)[0] in _PUNCT_CATEGORIES else c for c in text)
        return " ".join(text.split())


def raw(text: str) -> str:
    """Minimal normalisation applied to every metric: NFC and whitespace collapsing."""
    return " ".join(unicodedata.normalize("NFC", text).split())


# --------------------------------------------------------------------------- per-line stats


@dataclass
class LineStats:
    ref_chars: int
    char_errors: int
    char_sub: int
    char_del: int
    char_ins: int
    ref_words: int
    word_errors: int
    word_ins: int
    corrections: int = 0  # hyp word is a real word, ref word is not

    @classmethod
    def compute(cls, ref: str, hyp: str, lexicon: set[str] | None = None) -> "LineStats":
        cops = align(ref, hyp)
        rw, hw = ref.split(), hyp.split()
        wops = align(rw, hw)
        corrections = 0
        if lexicon is not None:
            for op, i, j in wops:
                if op == "S" and _is_word(hw[j], lexicon) and not _is_word(rw[i], lexicon):
                    corrections += 1
        return cls(
            ref_chars=len(ref),
            char_errors=sum(op != "=" for op, _, _ in cops),
            char_sub=sum(op == "S" for op, _, _ in cops),
            char_del=sum(op == "D" for op, _, _ in cops),
            char_ins=sum(op == "I" for op, _, _ in cops),
            ref_words=len(rw),
            word_errors=sum(op != "=" for op, _, _ in wops),
            word_ins=sum(op == "I" for op, _, _ in wops),
            corrections=corrections,
        )


def _strip_word(w: str) -> str:
    return "".join(c for c in w if unicodedata.category(c)[0] not in _PUNCT_CATEGORIES).lower()


def _is_word(w: str, lexicon: set[str]) -> bool:
    w = _strip_word(w)
    return bool(w) and w in lexicon


def load_lexicon(path) -> set[str]:
    """One word per line (first whitespace-separated field); lowercased."""
    words = set()
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                words.add(line.split()[0].lower())
    return words


# --------------------------------------------------------------------------- corpus metrics


def _rate(num: np.ndarray, den: np.ndarray) -> float:
    d = den.sum()
    return float(num.sum() / d) if d else float("nan")


@dataclass
class Report:
    n_lines: int
    cer: float
    wer: float
    cer_ci: tuple[float, float]
    wer_ci: tuple[float, float]
    sub_rate: float
    del_rate: float
    ins_rate: float
    word_ins_rate: float
    correction_rate: float | None

    def as_dict(self) -> dict:
        return asdict(self)


def stats_arrays(stats: Iterable[LineStats]) -> dict[str, np.ndarray]:
    stats = list(stats)
    keys = LineStats.__dataclass_fields__.keys()
    return {k: np.array([getattr(s, k) for s in stats], dtype=np.int64) for k in keys}


def bootstrap_ci(
    num: np.ndarray,
    den: np.ndarray,
    n_boot: int = 2000,
    alpha: float = 0.05,
    seed: int = 0,
) -> tuple[float, float]:
    """Percentile bootstrap CI of a corpus-level ratio, resampling lines."""
    rng = np.random.default_rng(seed)
    n = len(num)
    idx = rng.integers(0, n, size=(n_boot, n))
    rates = num[idx].sum(1) / np.maximum(den[idx].sum(1), 1)
    lo, hi = np.quantile(rates, [alpha / 2, 1 - alpha / 2])
    return float(lo), float(hi)


def evaluate(
    refs: Sequence[str],
    hyps: Sequence[str],
    normalizer: Callable[[str], str] = raw,
    lexicon: set[str] | None = None,
    n_boot: int = 2000,
    seed: int = 0,
) -> tuple[Report, dict[str, np.ndarray]]:
    if len(refs) != len(hyps):
        raise ValueError(f"{len(refs)} references but {len(hyps)} hypotheses")
    stats = [LineStats.compute(normalizer(r), normalizer(h), lexicon) for r, h in zip(refs, hyps)]
    a = stats_arrays(stats)
    rc, rw = a["ref_chars"], a["ref_words"]
    report = Report(
        n_lines=len(stats),
        cer=_rate(a["char_errors"], rc),
        wer=_rate(a["word_errors"], rw),
        cer_ci=bootstrap_ci(a["char_errors"], rc, n_boot, seed=seed),
        wer_ci=bootstrap_ci(a["word_errors"], rw, n_boot, seed=seed),
        sub_rate=_rate(a["char_sub"], rc),
        del_rate=_rate(a["char_del"], rc),
        ins_rate=_rate(a["char_ins"], rc),
        word_ins_rate=_rate(a["word_ins"], rw),
        correction_rate=_rate(a["corrections"], rw) if lexicon is not None else None,
    )
    return report, a


def paired_bootstrap(
    errors_a: np.ndarray,
    errors_b: np.ndarray,
    den: np.ndarray,
    n_boot: int = 10000,
    seed: int = 0,
) -> dict[str, float]:
    """Paired bootstrap of the difference rate(A) - rate(B) on the same lines.

    Returns the observed difference, its 95% CI and a two-sided p-value (share of
    resamples whose difference has the opposite sign of the observed one, doubled).
    """
    rng = np.random.default_rng(seed)
    n = len(den)
    idx = rng.integers(0, n, size=(n_boot, n))
    d = den[idx].sum(1)
    diff = (errors_a[idx].sum(1) - errors_b[idx].sum(1)) / np.maximum(d, 1)
    observed = (errors_a.sum() - errors_b.sum()) / max(den.sum(), 1)
    if observed > 0:
        p = 2 * float(np.mean(diff <= 0))
    elif observed < 0:
        p = 2 * float(np.mean(diff >= 0))
    else:
        p = 1.0
    lo, hi = np.quantile(diff, [0.025, 0.975])
    return {"diff": float(observed), "ci_low": float(lo), "ci_high": float(hi), "p_value": min(p, 1.0)}
