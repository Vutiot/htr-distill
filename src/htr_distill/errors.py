"""Word-level error typology, to see *how* a model is wrong, not only how often.

Each word-level edit between reference and hypothesis falls into one category, checked
in this order:

- ``case``: same word up to capitalisation;
- ``accent``: same word up to accents;
- ``punct``: same word up to punctuation and symbols;
- ``abbrev_expanded``: the reference is an abbreviation (has ``°``, ends with ``.``, or is
  a short word) and the hypothesis is longer and starts with the same letter — the
  teacher "developed" an abbreviation;
- ``proper_noun``: the reference word is capitalised, 3+ letters, not at line start, and read as
  another word;
- ``modernised``: with a lexicon, the hypothesis is a dictionary word and the reference
  is not (``correction`` in :mod:`htr_distill.metrics`);
- ``other_sub``, ``insertion``, ``deletion``.

The categories are heuristics: use them to compare models on the same lines, and read
the examples (``--examples``) before quoting a number.

    python -m htr_distill.errors data/popp/test/gt.jsonl results/popp_test/teacher.jsonl
"""

from __future__ import annotations

import argparse
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Sequence

from .metrics import _strip_word, align, load_lexicon, raw

CATEGORIES = (
    "case",
    "accent",
    "punct",
    "abbrev_expanded",
    "proper_noun",
    "modernised",
    "other_sub",
    "insertion",
    "deletion",
)


def _no_accents(w: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", w) if unicodedata.category(c) != "Mn")


def _is_abbrev(w: str) -> bool:
    return "°" in w or (w.endswith(".") and len(w) <= 5) or (len(w) <= 3 and w.isalpha())


def classify(ref_w: str, hyp_w: str, position: int, lexicon: set[str] | None = None) -> str:
    if ref_w.lower() == hyp_w.lower():
        return "case"
    if _no_accents(ref_w).lower() == _no_accents(hyp_w).lower():
        return "accent"
    if _strip_word(ref_w) and _strip_word(ref_w) == _strip_word(hyp_w):
        return "punct"
    r, h = _strip_word(ref_w), _strip_word(hyp_w)
    if _is_abbrev(ref_w) and r and h and len(h) > len(r) and h[0] == r[0]:
        return "abbrev_expanded"
    if position > 0 and ref_w[:1].isupper() and len(r) >= 3:
        return "proper_noun"
    if lexicon is not None and h in lexicon and r not in lexicon:
        return "modernised"
    return "other_sub"


def typology(
    refs: Sequence[str], hyps: Sequence[str], lexicon: set[str] | None = None
) -> tuple[Counter, dict[str, list[tuple[str, str]]], int]:
    counts: Counter = Counter()
    examples: dict[str, list[tuple[str, str]]] = defaultdict(list)
    n_ref_words = 0
    for ref, hyp in zip(refs, hyps):
        rw, hw = raw(ref).split(), raw(hyp).split()
        n_ref_words += len(rw)
        for op, i, j in align(rw, hw):
            if op == "=":
                continue
            if op == "S":
                cat = classify(rw[i], hw[j], i, lexicon)
                pair = (rw[i], hw[j])
            elif op == "I":
                cat, pair = "insertion", ("", hw[j])
            else:
                cat, pair = "deletion", (rw[i], "")
            counts[cat] += 1
            examples[cat].append(pair)
    return counts, examples, n_ref_words


def main(argv: list[str] | None = None) -> None:
    from .evaluate import load_pairs

    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("gt")
    p.add_argument("pred")
    p.add_argument("--lexicon")
    p.add_argument("--examples", type=int, default=5, help="most frequent pairs shown per category")
    args = p.parse_args(argv)
    _, refs, hyps, _ = load_pairs(args.gt, args.pred, only_predicted=True)
    lexicon = load_lexicon(args.lexicon) if args.lexicon else None
    counts, examples, n = typology(refs, hyps, lexicon)
    total = sum(counts.values())
    print(f"{len(refs)} lines, {n} reference words, {total} word errors (WER {100 * total / max(n, 1):.2f}%)")
    for cat in CATEGORIES:
        if counts[cat]:
            top = Counter(examples[cat]).most_common(args.examples)
            shown = ", ".join(f"{r!r}->{h!r}" + (f" x{k}" if k > 1 else "") for (r, h), k in top)
            print(f"{cat:>16}: {counts[cat]:5d} ({100 * counts[cat] / max(total, 1):4.1f}% of errors)  {shown}")


if __name__ == "__main__":
    main()
