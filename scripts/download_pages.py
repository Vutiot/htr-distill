"""Download the page images of an IIIF manifest, slowly, and resume where it stopped.

    python scripts/download_pages.py --out data/poissy_pages

Pages are saved as ``NNN.jpg``, NNN being the canvas number counted from 0. The INHA server answers 429 to faster
downloads than one image every two seconds.
"""

from __future__ import annotations

import argparse
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

POISSY = "https://bibliotheque-numerique.inha.fr/iiif/2735/manifest"


def get(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "htr-research-script/1.0"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read()


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--manifest", default=POISSY)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--exclude", type=Path, help="text file of page ids to skip, one per line, # for comments")
    p.add_argument("--delay", type=float, default=2.0, help="seconds between two images")
    args = p.parse_args()

    args.out.mkdir(parents=True, exist_ok=True)
    skip = set()
    if args.exclude:
        skip = {row.split("#")[0].strip() for row in args.exclude.read_text(encoding="utf-8").splitlines()}
    canvases = json.loads(get(args.manifest))["sequences"][0]["canvases"]
    todo = [n for n in range(len(canvases)) if f"{n:03d}" not in skip and not (args.out / f"{n:03d}.jpg").exists()]
    delay = args.delay
    for _ in range(5):
        failed = []
        for n in todo:
            try:
                data = get(canvases[n]["images"][0]["resource"]["@id"])
                part = args.out / f"{n:03d}.part"
                part.write_bytes(data)
                part.rename(args.out / f"{n:03d}.jpg")
            except urllib.error.HTTPError as error:
                failed.append(n)
                delay = min(delay * 1.4, 10)
                retry_after = error.headers.get("Retry-After") or ""
                time.sleep(int(retry_after) if retry_after.isdigit() else 20)
            except OSError:
                failed.append(n)
            time.sleep(delay)
        todo = failed
        if not todo:
            break
    print(f"{len(list(args.out.glob('*.jpg')))} pages in {args.out}, {len(todo)} missing")


if __name__ == "__main__":
    main()
