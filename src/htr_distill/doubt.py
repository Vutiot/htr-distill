"""Does the teacher know when it is wrong? Scores predictions that list their doubtful words.

Predictions carry a ``doubtful`` list per line (``--prompt-version v1-doubt`` of
``scripts/teacher_annotate.py``). Words are compared after the ``nopunct`` level of the
normalisation ladder, so conventions do not count as errors. A *silent* error is a wrong or
missing word that no doubt announces: a missing word cannot be flagged, so it is always silent.

    python -m htr_distill.doubt data/popp/validation/gt.jsonl PRED --conventions popp
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from collections.abc import Callable, Sequence
from pathlib import Path

from .data import read_gt, read_jsonl
from .metrics import align, edit_distance
from .normalize import CONVENTIONS, Level


def flags(hyp_words: Sequence[str], doubtful: Sequence[str], norm: Callable[[str], str]) -> list[bool]:
    """Mark the words of the transcription named in ``doubtful`` (each mention marks one word)."""
    left = Counter(w for item in doubtful for w in norm(item).split())
    out = []
    for w in hyp_words:
        out.append(left[w] > 0)
        left[w] -= left[w] > 0
    return out


def name_span(ref_words: Sequence[str]) -> int:
    """Length of the leading name of a POPP line: everything before the first number."""
    return next((i for i, w in enumerate(ref_words) if any(c.isdigit() for c in w)), 0)


def doubt_metrics(
    refs: Sequence[str], hyps: Sequence[str], doubts: Sequence[Sequence[str]], norm: Callable[[str], str]
) -> dict:
    c: Counter = Counter()
    chars = {True: [0, 0], False: [0, 0]}
    lines = Counter()
    for ref, hyp, doubtful in zip(refs, hyps, doubts):
        r, h = norm(ref).split(), norm(hyp).split()
        flagged = flags(h, doubtful, norm)
        n_name = name_span(r)
        c["ref_words"] += len(r)
        c["name_words"] += n_name
        c["hyp_words"] += len(h)
        c["flagged"] += sum(flagged)
        for op, i, j in align(r, h):
            if op == "=":
                continue
            told = j is not None and flagged[j]
            c["errors"] += 1
            c["silent"] += not told
            c["flagged_errors"] += told
            if i is not None and i < n_name:
                c["name_errors"] += 1
                c["name_silent"] += not told
        key = bool(doubtful)
        lines[key] += 1
        chars[key][0] += edit_distance(norm(ref), norm(hyp))
        chars[key][1] += len(norm(ref))

    def rate(a: float, b: float) -> float | None:
        return a / b if b else None

    return {
        "n_lines": len(refs),
        "error_rate": rate(c["errors"], c["ref_words"]),
        "silent_rate": rate(c["silent"], c["ref_words"]),
        "flagged_rate": rate(c["flagged"], c["hyp_words"]),
        "flag_precision": rate(c["flagged_errors"], c["flagged"]),
        "flag_recall": rate(c["flagged_errors"], c["errors"]),
        "name_error_rate": rate(c["name_errors"], c["name_words"]),
        "name_silent_rate": rate(c["name_silent"], c["name_words"]),
        "n_name_words": c["name_words"],
        "lines_flagged": lines[True],
        "cer_flagged_lines": rate(*chars[True]),
        "cer_other_lines": rate(*chars[False]),
        "cer": rate(chars[True][0] + chars[False][0], chars[True][1] + chars[False][1]),
    }


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("gt", type=Path)
    p.add_argument("pred", type=Path)
    p.add_argument("--conventions", default="none", choices=tuple(CONVENTIONS))
    p.add_argument("--out", type=Path)
    args = p.parse_args(argv)
    gt = read_gt(args.gt)
    recs = read_jsonl(args.pred)
    report = doubt_metrics(
        [gt[r["id"]] for r in recs],
        [r["text"] for r in recs],
        [r.get("doubtful") or [] for r in recs],
        Level("nopunct", args.conventions),
    )
    if args.out:
        args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    for k, v in report.items():
        print(f"{k:>18}: {v if isinstance(v, int) or v is None else f'{100 * v:.1f}%'}")


if __name__ == "__main__":
    main()
