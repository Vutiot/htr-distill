"""Prepare the folders used to train and test the students on Poissy.

    python scripts/make_student_sets.py --train-dir data/poissy_train --out data/poissy_students

Writes ``train``, ``val`` (the hand-checked pilot) and ``test``, each with ``images/`` and ``gt.jsonl`` (text, width),
the same three with whitened paper (``train_white``...) for PyLaia, and ``labels-200.jsonl``, ``labels-1000.jsonl``,
``labels-5000.jsonl``: the teacher's readings of the first N training lines. The library's credit lines are left out,
so a file holds slightly fewer than N lines.
"""

from __future__ import annotations

import argparse
import json
import shutil
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from PIL import Image
from whiten_lines import whiten

CREDIT = "Institut national d'histoire de l'art"
SIZES = (200, 1000, 5000)


def read(path: Path) -> list[dict]:
    return [json.loads(row) for row in path.read_text(encoding="utf-8").splitlines() if row.strip()]


def write(path: Path, rows: list[dict]) -> None:
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")


def prepare(job: tuple[Path, Path, Path]) -> tuple[int, int]:
    source, colour, white = job
    image = Image.open(source)
    if source != colour:
        shutil.copy(source, colour)
    whiten(image).save(white)
    return image.size


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--corpus", type=Path, default=Path("corpus/poissy"))
    p.add_argument("--train-dir", type=Path, required=True, help="folder written by extract_lines.py")
    p.add_argument("--teacher", type=Path, default=Path("results/poissy_train/teacher-opus-5-6-v1-b25.jsonl"))
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--jobs", type=int, default=4)
    args = p.parse_args()

    order = (args.corpus / "train-ids.txt").read_text(encoding="utf-8").split()
    labels = {r["id"]: r["text"] for r in read(args.teacher)}
    missing = [i for i in order if i not in labels]
    if missing:
        raise SystemExit(f"{len(missing)} training lines have no teacher reading")
    train = [{"id": i, "text": labels[i]} for i in order]
    splits = {
        "train": (args.train_dir, [r for r in train if CREDIT not in r["text"]]),
        "val": (args.corpus / "pilot", [r for r in read(args.corpus / "pilot" / "gt.jsonl") if r["text"]]),
        "test": (args.corpus / "test", read(args.corpus / "test" / "gt.jsonl")),
    }
    for name, (source, rows) in splits.items():
        folders = [args.out / name, args.out / f"{name}_white"]
        for folder in folders:
            (folder / "images").mkdir(parents=True, exist_ok=True)
        jobs = [(source / "images" / f"{r['id']}.png", *(f / "images" / f"{r['id']}.png" for f in folders)) for r in rows]
        with ProcessPoolExecutor(args.jobs) as pool:
            sizes = list(pool.map(prepare, jobs, chunksize=32))
        rows = [{"id": r["id"], "text": r["text"], "width": w, "height": h} for r, (w, h) in zip(rows, sizes)]
        for folder in folders:
            write(folder / "gt.jsonl", rows)
        print(f"{name}: {len(rows)} lines")
    for n in SIZES:
        rows = [r for r in train[:n] if CREDIT not in r["text"]]
        write(args.out / f"labels-{n}.jsonl", rows)
        print(f"labels-{n}: {len(rows)} lines")


if __name__ == "__main__":
    main()
