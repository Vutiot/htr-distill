"""Score a predictions file against a ground-truth file.

Predictions are JSONL with ``{"id": ..., "text": ...}`` per line (extra keys are kept but
ignored), the same format every model wrapper in ``scripts/`` writes. A line missing from
the predictions counts as an empty transcription, so a crashed run cannot look better
than it is.

    python -m htr_distill.evaluate data/rimes/test/gt.jsonl results/rimes_test/pylaia.jsonl
    python -m htr_distill.evaluate GT PRED_A --compare PRED_B
    python -m htr_distill.evaluate data/popp/test/gt.jsonl PRED --conventions popp

Besides ``raw`` and ``normalized`` the report holds ``levels``: CER/WER along the
normalisation ladder of :mod:`htr_distill.normalize` (raw, typo, nocase, nopunct,
noaccent), so the share of the error due to typography, case, punctuation, accents or
dataset conventions can be read off directly.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .data import read_gt, read_jsonl
from .metrics import Normalizer, evaluate, load_lexicon, paired_bootstrap, raw
from .normalize import CONVENTIONS, ladder


def load_pairs(
    gt_path: Path, pred_path: Path, only_predicted: bool = False
) -> tuple[list[str], list[str], list[str], int]:
    gt = read_gt(gt_path)
    preds = {r["id"]: r.get("text") or "" for r in read_jsonl(pred_path)}
    ids = sorted(i for i in gt if i in preds) if only_predicted else sorted(gt)
    missing = sum(i not in preds for i in ids)
    return ids, [gt[i] for i in ids], [preds.get(i, "") for i in ids], missing


def score(
    gt_path: Path,
    pred_path: Path,
    lexicon: set[str] | None = None,
    n_boot: int = 2000,
    only_predicted: bool = False,
    conventions: str = "none",
):
    ids, refs, hyps, missing = load_pairs(gt_path, pred_path, only_predicted)
    out = {"gt": str(gt_path), "pred": str(pred_path), "missing": missing}
    arrays = {}
    for name, norm in (("raw", raw), ("normalized", Normalizer())):
        rep, arrays[name] = evaluate(refs, hyps, normalizer=norm, lexicon=lexicon, n_boot=n_boot)
        out[name] = rep.as_dict()
    out["conventions"] = conventions
    out["levels"] = {}
    for name, norm in ladder(conventions):
        rep, _ = evaluate(refs, hyps, normalizer=norm, lexicon=lexicon, n_boot=n_boot)
        out["levels"][name] = rep.as_dict()
    return out, arrays


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("gt", type=Path)
    p.add_argument("pred", type=Path)
    p.add_argument("--compare", type=Path, help="second predictions file for a paired test")
    p.add_argument("--lexicon", type=Path, help="word list used for the correction rate")
    p.add_argument("--out", type=Path, help="write the JSON report here")
    p.add_argument(
        "--only-predicted",
        action="store_true",
        help="score only the lines present in PRED (for subset runs); by default missing lines count as empty",
    )
    p.add_argument(
        "--conventions",
        default="none",
        choices=tuple(CONVENTIONS),
        help="dataset conventions neutralised in the ladder levels (e.g. popp: d° = do = dito)",
    )
    args = p.parse_args(argv)

    lexicon = load_lexicon(args.lexicon) if args.lexicon else None
    report, arrays = score(args.gt, args.pred, lexicon, only_predicted=args.only_predicted, conventions=args.conventions)
    if args.compare:
        report_b, arrays_b = score(args.gt, args.compare, lexicon, only_predicted=args.only_predicted, conventions=args.conventions)
        report["compare"] = {"pred": str(args.compare), "report": report_b}
        for name in ("raw", "normalized"):
            a, b = arrays[name], arrays_b[name]
            report["compare"][f"{name}_cer_diff"] = paired_bootstrap(a["char_errors"], b["char_errors"], a["ref_chars"])
            report["compare"][f"{name}_wer_diff"] = paired_bootstrap(a["word_errors"], b["word_errors"], a["ref_words"])

    text = json.dumps(report, indent=2, ensure_ascii=False)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n", encoding="utf-8")
    for name in ("raw", "normalized"):
        r = report[name]
        print(
            f"{name:>10}: CER {100 * r['cer']:.2f}% [{100 * r['cer_ci'][0]:.2f}, {100 * r['cer_ci'][1]:.2f}]"
            f"  WER {100 * r['wer']:.2f}% [{100 * r['wer_ci'][0]:.2f}, {100 * r['wer_ci'][1]:.2f}]"
            f"  ({r['n_lines']} lines, {report['missing']} missing)"
        )
    conv = "" if args.conventions == "none" else f", conventions={args.conventions}"
    print(f"ladder{conv}: " + "  ".join(
        f"{name} {100 * r['cer']:.2f}/{100 * r['wer']:.2f}" for name, r in report["levels"].items()
    ) + "  (CER/WER %)")
    if args.compare:
        d = report["compare"]["raw_cer_diff"]
        print(f"CER A-B: {100 * d['diff']:+.2f} pts [{100 * d['ci_low']:+.2f}, {100 * d['ci_high']:+.2f}], p={d['p_value']:.3f}")


if __name__ == "__main__":
    main()
