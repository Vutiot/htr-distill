"""Compare teacher runs on the same lines: CER by level, numbers, codes, paired differences, second reader.

    python scripts/compare_teachers.py --ref opus=A.jsonl,B.jsonl --run astra-low=C.jsonl --run carbon=D.jsonl

Every run is scored on the lines common to all runs given. Paired differences are against the first
``--ref`` run (raw CER, 95 % bootstrap interval over lines). Second reader: for the first reference run
and each other run, the reference words with no matching word in the other run (disputed), how many of
the reference's word errors they hold, and the words both agree on that differ from the ground truth.
"""

from __future__ import annotations

import argparse
import json
import random
from collections import Counter
from pathlib import Path

from htr_distill.data import read_gt, read_jsonl
from htr_distill.errors import digit_metrics, numbers
from htr_distill.metrics import align, edit_distance
from htr_distill.normalize import Level

LEVELS = ("raw", "typo", "nopunct")


def load(spec: str) -> tuple[str, list[dict[str, str]]]:
    name, files = spec.split("=", 1)
    return name, [{r["id"]: r["text"] for r in read_jsonl(Path(f))} for f in files.split(",")]


def codes(t: str) -> Counter:
    return Counter(n for n in numbers(t) if len(n) == 5)


def score(gt, run, ids) -> dict:
    out = {}
    for lev in LEVELS:
        n = Level(lev, "popp")
        out[lev] = round(100 * sum(edit_distance(n(gt[i]), n(run[i])) for i in ids) / sum(len(n(gt[i])) for i in ids), 2)
    d = digit_metrics([gt[i] for i in ids], [run[i] for i in ids])
    out["numbers"] = round(100 * d["exact"], 1)
    out["codes_right"] = sum(sum((codes(gt[i]) & codes(run[i])).values()) for i in ids)
    out["codes"] = sum(sum(codes(gt[i]).values()) for i in ids)
    return out


def paired(gt, a, b, ids, reps=2000, seed=0) -> tuple[float, float, float]:
    n = Level("raw", "popp")
    ea = [edit_distance(n(gt[i]), n(a[i])) for i in ids]
    eb = [edit_distance(n(gt[i]), n(b[i])) for i in ids]
    ln = [len(n(gt[i])) for i in ids]
    diff = lambda s: 100 * (sum(eb[k] for k in s) - sum(ea[k] for k in s)) / sum(ln[k] for k in s)
    rng = random.Random(seed)
    boots = sorted(diff([rng.randrange(len(ids)) for _ in ids]) for _ in range(reps))
    return round(diff(range(len(ids))), 2), round(boots[int(0.025 * reps)], 2), round(boots[int(0.975 * reps)], 2)


def second_reader(gt, ref, other, ids) -> dict:
    n = Level("nopunct", "popp")
    out = Counter()
    for i in ids:
        o, c, r = n(ref[i]).split(), n(other[i]).split(), n(gt[i]).split()
        wrong = [False] * len(o)
        for op, _, j in align(r, o):
            if j is not None and op != "=":
                wrong[j] = True
        same = {j for op, j, _ in align(o, c) if op == "=" and j is not None}
        out["words"] += len(o)
        out["errors"] += sum(wrong)
        out["disputed"] += len(o) - len(same)
        out["disputed_errors"] += sum(w for j, w in enumerate(wrong) if j not in same)
        out["agreed_wrong"] += sum(w for j, w in enumerate(wrong) if j in same)
    return dict(out)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--gt", type=Path, default=Path("data/popp/validation/gt.jsonl"))
    p.add_argument("--ref", required=True)
    p.add_argument("--run", action="append", default=[])
    p.add_argument("--out", type=Path)
    a = p.parse_args()
    gt = read_gt(a.gt)
    groups = [load(a.ref)] + [load(s) for s in a.run]
    ids = sorted(set.intersection(*(set(r) for _, runs in groups for r in runs)))
    res = {"lines": len(ids), "scores": {}, "paired": {}, "second_reader": {}}
    ref0 = groups[0][1][0]
    for name, runs in groups:
        for k, r in enumerate(runs, 1):
            res["scores"][f"{name}#{k}"] = score(gt, r, ids)
            if r is not ref0:
                res["paired"][f"{name}#{k} - {groups[0][0]}#1"] = paired(gt, ref0, r, ids)
                res["second_reader"][f"{groups[0][0]}#1 / {name}#{k}"] = second_reader(gt, ref0, r, ids)
    print(json.dumps(res, indent=1))
    if a.out:
        a.out.write_text(json.dumps(res, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
