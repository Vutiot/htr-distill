"""Cut page images into line images from kraken baseline segmentations.

    kraken -i page.jpg page.json segment -bl
    python scripts/extract_lines.py --pages pages/ --seg seg/ --out data/poissy

Each line is cropped along its polygon (slightly enlarged). What lies outside the polygon is painted with the
local paper colour, so that neighbouring lines do not leak in, and the crop is resized to 128 px high like the
Teklia line datasets. ``lines.jsonl`` keeps the page, the polygon and the baseline of every line.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HEIGHT = 128


def keep(line: dict, page_w: int, page_h: int, min_width: float) -> bool:
    """Drop folio numbers and stamps (too short) and the library's credit line at the foot of the image."""
    if not line.get("boundary") or not line.get("baseline"):
        return False
    xs = [p[0] for p in line["baseline"]]
    ys = [p[1] for p in line["baseline"]]
    if max(xs) - min(xs) < min_width * page_w:
        return False
    centre = (min(xs) + max(xs)) / 2 / page_w
    credit = min(ys) > 0.971 * page_h and abs(centre - 0.5) < 0.02 and max(xs) - min(xs) < 0.35 * page_w
    return not credit


def crop(page: Image.Image, boundary: list[list[int]], margin: int) -> Image.Image:
    xs, ys = zip(*boundary)
    pad = margin + 2
    box = (
        max(min(xs) - pad, 0),
        max(min(ys) - pad, 0),
        min(max(xs) + pad, page.width),
        min(max(ys) + pad, page.height),
    )
    region = page.crop(box)
    mask = Image.new("L", region.size, 0)
    ImageDraw.Draw(mask).polygon([(x - box[0], y - box[1]) for x, y in boundary], fill=255)
    mask = mask.filter(ImageFilter.MaxFilter(2 * margin + 1))
    # Ink covers little of a line: a high percentile inside the polygon is the paper.
    paper = np.percentile(np.asarray(region)[np.asarray(mask) > 0], 70, axis=0)
    out = Image.new("RGB", region.size, tuple(int(v) for v in paper))
    out.paste(region, mask=mask)
    return out.resize((max(1, round(out.width * HEIGHT / out.height)), HEIGHT), Image.Resampling.LANCZOS)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--pages", type=Path, required=True)
    p.add_argument("--seg", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--exclude", type=Path, help="text file listing the page ids to skip, one per line, # for comments")
    p.add_argument("--min-width", type=float, default=0.08, help="shortest baseline kept, as a share of the page width")
    p.add_argument("--margin", type=int, default=6, help="pixels added around the polygon")
    args = p.parse_args()

    skip = set()
    if args.exclude:
        rows = (row.split("#")[0].strip() for row in args.exclude.read_text(encoding="utf-8").splitlines())
        skip = {row for row in rows if row}
    images = args.out / "images"
    images.mkdir(parents=True, exist_ok=True)
    n_pages = n_lines = 0
    with (args.out / "lines.jsonl").open("w", encoding="utf-8") as f:
        for seg in sorted(args.seg.glob("*.json")):
            if seg.stem in skip:
                continue
            page = Image.open(args.pages / f"{seg.stem}.jpg").convert("RGB")
            lines = json.loads(seg.read_text(encoding="utf-8"))["lines"]
            n_pages += 1
            for k, line in enumerate(lines):
                if not keep(line, page.width, page.height, args.min_width):
                    continue
                line_id = f"poissy_{seg.stem}_{k:03d}"
                crop(page, line["boundary"], args.margin).save(images / f"{line_id}.png")
                row = {"id": line_id, "page": seg.stem, "baseline": line["baseline"], "boundary": line["boundary"]}
                f.write(json.dumps(row) + "\n")
                n_lines += 1
    print(f"{n_lines} lines from {n_pages} pages")


if __name__ == "__main__":
    main()
