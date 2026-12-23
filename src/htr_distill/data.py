"""Loading the Teklia line datasets and exporting them for the different models.

Every line gets a stable id ``{split}_{index:05d}`` (index in the parquet file), so that
predictions from any model (PyLaia, a VLM, the teacher) can be joined with the ground truth.

The on-disk export layout, shared by all models, is::

    data/<dataset>/<split>/images/<id>.png
    data/<dataset>/<split>/gt.jsonl        one {"id", "text", "width", "height"} per line
"""

from __future__ import annotations

import argparse
import io
import json
import urllib.request
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

DATASETS = {
    "rimes": "Teklia/RIMES-2011-line",
    "popp": "Teklia/POPP-line",
    "belfort": "Teklia/Belfort-line",
}
SPLITS = ("train", "validation", "test")
HF_PARQUET_URL = "https://huggingface.co/api/datasets/{repo}/parquet/default/{split}/0.parquet"


@dataclass(frozen=True)
class Line:
    id: str
    text: str
    image_bytes: bytes

    def image(self):
        from PIL import Image

        return Image.open(io.BytesIO(self.image_bytes))


def line_id(split: str, index: int) -> str:
    return f"{split}_{index:05d}"


def parquet_path(root: Path, dataset: str, split: str) -> Path:
    return Path(root) / "raw" / dataset / f"{split}.parquet"


def download(dataset: str, split: str, root: Path = Path("data")) -> Path:
    """Download one split of a Teklia dataset as parquet (no-op if already present)."""
    dest = parquet_path(root, dataset, split)
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    url = HF_PARQUET_URL.format(repo=DATASETS[dataset], split=split)
    tmp = dest.with_suffix(".part")
    with urllib.request.urlopen(url) as resp, open(tmp, "wb") as fh:
        while chunk := resp.read(1 << 20):
            fh.write(chunk)
    tmp.rename(dest)
    return dest


def iter_lines(path: Path, limit: int | None = None, batch_size: int = 256) -> Iterator[Line]:
    """Stream lines from a parquet file without loading it whole (Belfort train is 1.4 GB)."""
    import pyarrow.parquet as pq

    split = Path(path).stem
    pf = pq.ParquetFile(path)
    index = 0
    for batch in pf.iter_batches(batch_size=batch_size, columns=["image", "text"]):
        for row in batch.to_pylist():
            if limit is not None and index >= limit:
                return
            yield Line(id=line_id(split, index), text=row["text"], image_bytes=row["image"]["bytes"])
            index += 1


def export(path: Path, out_dir: Path, limit: int | None = None) -> int:
    """Write the lines of one parquet split as grayscale PNGs plus a gt.jsonl file."""
    out_dir = Path(out_dir)
    img_dir = out_dir / "images"
    img_dir.mkdir(parents=True, exist_ok=True)
    n = 0
    with open(out_dir / "gt.jsonl", "w", encoding="utf-8") as gt:
        for line in iter_lines(path, limit=limit):
            im = line.image().convert("L")
            im.save(img_dir / f"{line.id}.png")
            rec = {"id": line.id, "text": line.text, "width": im.width, "height": im.height}
            gt.write(json.dumps(rec, ensure_ascii=False) + "\n")
            n += 1
    return n


def read_jsonl(path: Path) -> list[dict]:
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def read_gt(path: Path) -> dict[str, str]:
    """Reference texts by line id. Lines with a ``status`` (illegible, cut) are not scored."""
    return {r["id"]: r["text"] for r in read_jsonl(path) if not r.get("status")}


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description="Download and export Teklia line datasets.")
    p.add_argument("datasets", nargs="+", choices=sorted(DATASETS))
    p.add_argument("--splits", nargs="+", default=["test"], choices=SPLITS)
    p.add_argument("--root", type=Path, default=Path("data"))
    p.add_argument("--limit", type=int, default=None, help="export only the first N lines")
    p.add_argument("--download-only", action="store_true")
    args = p.parse_args(argv)
    for ds in args.datasets:
        for split in args.splits:
            src = download(ds, split, args.root)
            if args.download_only:
                print(f"{ds}/{split}: {src}")
                continue
            n = export(src, args.root / ds / split, limit=args.limit)
            print(f"{ds}/{split}: {n} lines -> {args.root / ds / split}")


if __name__ == "__main__":
    main()
