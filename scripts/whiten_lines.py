"""Turn the paper of line images white, for models trained on white backgrounds (RIMES).

Each image is divided by its local paper colour, then stretched so that ink is black.

    python scripts/whiten_lines.py --split-dir corpus/poissy/pilot --out-dir data/poissy_pilot_white
"""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter


def whiten(image: Image.Image) -> Image.Image:
    grey = image.convert("L")
    paper = grey.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(15))
    ratio = np.asarray(grey, dtype="float32") / np.maximum(np.asarray(paper, dtype="float32"), 1)
    ink = min(float(np.percentile(ratio, 1)), 0.85)
    return Image.fromarray((np.clip((ratio - ink) / (0.9 - ink), 0, 1) * 255).astype("uint8"))


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--split-dir", type=Path, required=True, help="folder with images/ and gt.jsonl")
    p.add_argument("--out-dir", type=Path, required=True)
    args = p.parse_args()
    (args.out_dir / "images").mkdir(parents=True, exist_ok=True)
    shutil.copy(args.split_dir / "gt.jsonl", args.out_dir / "gt.jsonl")
    for path in sorted((args.split_dir / "images").glob("*.png")):
        whiten(Image.open(path)).save(args.out_dir / "images" / path.name)


if __name__ == "__main__":
    main()
