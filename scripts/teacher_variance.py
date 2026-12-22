"""Run-to-run variance of the teacher, and the "review only doubtful disagreements" rule.

Reads repeated runs of the same model and prompt (``--prompt-version v1-doubt``), then:

1. CER of each run, and how many lines and words change between two runs of the same model,
   compared with how many change between Opus and Carbon;
2. for each Opus/Carbon pair: the words where they disagree (Opus's words with no matching word
   in Carbon's line, after the ``nopunct`` level), how many of those words neither model flagged
   as doubtful, and how many of Opus's word errors would no longer be reviewed if those were dropped.

    python scripts/teacher_variance.py --opus A.jsonl B.jsonl --carbon C.jsonl D.jsonl
"""

from __future__ import annotations

import argparse
import itertools
import json
from pathlib import Path

from htr_distill.data import read_gt, read_jsonl
from htr_distill.doubt import flags
from htr_distill.metrics import align, edit_distance
from htr_distill.normalize import Level


def load(path: Path) -> dict[str, dict]:
    return {r["id"]: r for r in read_jsonl(path)}


def cer(gt: dict[str, str], run: dict[str, dict], ids: list[str], norm) -> float:
    err = sum(edit_distance(norm(gt[i]), norm(run[i]["text"])) for i in ids)
    return 100 * err / sum(len(norm(gt[i])) for i in ids)


def changed(a: dict[str, dict], b: dict[str, dict], ids: list[str], norm) -> tuple[float, float]:
    """Share of lines that differ, and share of a's words with no matching word in b."""
    lines = sum(norm(a[i]["text"]) != norm(b[i]["text"]) for i in ids)
    words = total = 0
    for i in ids:
        x, y = norm(a[i]["text"]).split(), norm(b[i]["text"]).split()
        total += len(x)
        words += sum(op != "=" for op, k, _ in align(x, y) if k is not None)
    return 100 * lines / len(ids), 100 * words / total


def doubt_rule(gt, opus, carbon, ids, norm) -> dict:
    """Opus is the annotation; review only the disputed Opus words, or only those someone doubts."""
    out = dict(words=0, errors=0, disputed=0, disputed_errors=0, flagged=0, flagged_errors=0, missing=0)
    for i in ids:
        o, c, r = norm(opus[i]["text"]).split(), norm(carbon[i]["text"]).split(), norm(gt[i]).split()
        fo = flags(o, opus[i].get("doubtful", []), norm)
        fc = flags(c, carbon[i].get("doubtful", []), norm)
        wrong = [False] * len(o)
        for op, k, j in align(r, o):
            if j is not None and op != "=":
                wrong[j] = True
            elif j is None:
                out["missing"] += 1
        # disputed Opus word j, and whether Carbon flagged the word it put in its place
        disputed, cflag = {}, {}
        for op, j, k in align(o, c):
            if j is not None and op != "=":
                disputed[j] = True
                cflag[j] = k is not None and fc[k]
        out["words"] += len(o)
        out["errors"] += sum(wrong)
        for j in disputed:
            out["disputed"] += 1
            out["disputed_errors"] += wrong[j]
            if fo[j] or cflag[j]:
                out["flagged"] += 1
                out["flagged_errors"] += wrong[j]
    return out


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--gt", type=Path, default=Path("data/popp/validation/gt.jsonl"))
    p.add_argument("--opus", type=Path, nargs="+", required=True)
    p.add_argument("--carbon", type=Path, nargs="+", required=True)
    p.add_argument("--out", type=Path)
    a = p.parse_args()
    gt = read_gt(a.gt)
    runs = {f"opus{n + 1}": load(f) for n, f in enumerate(a.opus)} | {f"carbon{n + 1}": load(f) for n, f in enumerate(a.carbon)}
    ids = sorted(set.intersection(*(set(r) for r in runs.values())))
    raw, nop = Level("raw", "popp"), Level("nopunct", "popp")
    res = {"lines": len(ids), "cer": {}, "pairs": {}, "doubt_rule": {}}
    print(f"{len(ids)} lines in every run")
    for k, r in runs.items():
        res["cer"][k] = {"raw": round(cer(gt, r, ids, raw), 2), "nopunct": round(cer(gt, r, ids, nop), 2)}
        print(f"{k:8} CER raw {res['cer'][k]['raw']:5.2f}  nopunct {res['cer'][k]['nopunct']:5.2f}")
    for x, y in itertools.combinations(runs, 2):
        lines, words = changed(runs[x], runs[y], ids, nop)
        res["pairs"][f"{x}-{y}"] = {"lines_pct": round(lines, 1), "words_pct": round(words, 1)}
        print(f"{x}-{y}: lines differ {lines:4.1f} %, words {words:4.1f} %")
    for x in (k for k in runs if k.startswith("opus")):
        for y in (k for k in runs if k.startswith("carbon")):
            d = doubt_rule(gt, runs[x], runs[y], ids, nop)
            res["doubt_rule"][f"{x}-{y}"] = d
            print(f"{x}-{y}: {d}")
    if a.out:
        a.out.write_text(json.dumps(res, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
