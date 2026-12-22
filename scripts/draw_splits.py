"""Draw the test and training lines of the Poissy corpus, on separate pages.

    python scripts/draw_splits.py --lines data/poissy/lines.jsonl --pilot corpus/poissy/pilot/lines.jsonl \
        --out corpus/poissy

The long building account (one hand) is 38 % of the lines: it is capped at 20 % of the training set and 18 % of the
test set. Test pages give no training line, and no test line comes from a pilot page. Training ids are written in
random order with the same share of building account all along, so that the first 200, 1,000 or 5,000 ids are the
three training sizes, each one included in the next.
"""

from __future__ import annotations

import argparse
import json
import random
from collections import defaultdict
from pathlib import Path

ACCOUNT = range(24, 156)  # pages of the building account


def draw(lines: list[dict], pilot: list[dict], seed: int = 1869) -> tuple[list[str], list[str]]:
    rng = random.Random(seed)
    pilot_ids = {r["id"] for r in pilot}
    pilot_pages = {r["page"] for r in pilot}
    pages: dict[bool, dict[str, list[str]]] = {True: defaultdict(list), False: defaultdict(list)}
    for r in lines:
        pages[int(r["page"]) in ACCOUNT][r["page"]].append(r["id"])

    test: list[str] = []
    pools = {}
    for account, n_pages, per_page in ((False, 36, 5), (True, 10, 4)):
        group = pages[account]
        candidates = sorted(p for p, ids in group.items() if p not in pilot_pages and len(ids) >= 2 * per_page)
        held_out = set(rng.sample(candidates, n_pages))
        for page in sorted(held_out):
            test += rng.sample(group[page], per_page)
        pool = [i for p in sorted(group) if p not in held_out for i in group[p] if i not in pilot_ids]
        rng.shuffle(pool)
        pools[account] = pool

    train: list[str] = []
    for _ in range(1000):  # blocks of five lines: four from the letters and minutes, one from the account
        block = [pools[False].pop() for _ in range(4)] + [pools[True].pop()]
        rng.shuffle(block)
        train += block
    return test, train


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--lines", type=Path, required=True)
    p.add_argument("--pilot", type=Path, required=True)
    p.add_argument("--rejected", type=Path, help="test lines dropped after looking at them (printed, pencil, bad cut)")
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    lines, pilot = ([json.loads(row) for row in path.open(encoding="utf-8")] for path in (args.lines, args.pilot))
    test, train = draw(lines, pilot)
    if args.rejected:
        dropped = {row.split("#")[0].strip() for row in args.rejected.read_text(encoding="utf-8").splitlines()}
        test = [i for i in test if i not in dropped]
    for name, ids in (("test", test), ("train", train)):
        (args.out / f"{name}-ids.txt").write_text("\n".join(ids) + "\n", encoding="utf-8")
        print(name, len(ids), "lines from", len({i.split("_")[1] for i in ids}), "pages")


if __name__ == "__main__":
    main()
