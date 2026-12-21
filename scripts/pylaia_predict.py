"""Run a PyLaia model on an exported split and write predictions as JSONL.

Runs inside the PyLaia environment (see envs/pylaia.md). Wraps ``pylaia-htr-decode-ctc``:
writes the image list, calls the CLI, and converts its output to
``{"id", "text", "confidence"}`` records.

    python scripts/pylaia_predict.py --model-dir models/pylaia-rimes \
        --split-dir data/rimes/test --out results/rimes_test/pylaia-rimes.jsonl
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--model-dir", type=Path, required=True, help="folder with model, weights.ckpt, syms.txt")
    p.add_argument("--checkpoint", default="weights.ckpt")
    p.add_argument("--split-dir", type=Path, required=True, help="folder with images/ and gt.jsonl")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--batch-size", type=int, default=8)
    p.add_argument("--gpus", type=int, default=0)
    p.add_argument("--language-model", action="store_true", help="decode with the model's n-gram LM")
    p.add_argument("--lm-weight", type=float, default=1.0)
    args = p.parse_args()

    model_dir = args.model_dir.resolve()
    img_dir = (args.split_dir / "images").resolve()
    ids = [json.loads(l)["id"] for l in open(args.split_dir / "gt.jsonl", encoding="utf-8") if l.strip()]

    with tempfile.TemporaryDirectory() as tmp:
        img_list = Path(tmp) / "img_list.txt"
        img_list.write_text("".join(f"{i}\n" for i in ids))
        cmd = [
            "pylaia-htr-decode-ctc",
            str(model_dir / "syms.txt"),
            str(img_list),
            f"--img_dirs=[{img_dir}]",
            f"--common.train_path={model_dir}",
            "--common.model_filename=model",
            f"--common.checkpoint={args.checkpoint}",
            "--common.experiment_dirname=.",
            f"--data.batch_size={args.batch_size}",
            "--data.color_mode=L",
            "--decode.use_symbols=true",
            "--decode.convert_spaces=true",
            "--decode.join_string=",
            "--decode.print_line_confidence_scores=true",
            f"--trainer.gpus={args.gpus}",
            "--trainer.progress_bar_refresh_rate=0",
            "--logging.to_stderr_level=WARNING",
        ]
        if args.language_model:
            cmd += [
                "--decode.use_language_model=true",
                f"--decode.language_model_path={model_dir / 'language_model.arpa.gz'}",
                f"--decode.tokens_path={model_dir / 'tokens.txt'}",
                f"--decode.lexicon_path={model_dir / 'lexicon.txt'}",
                f"--decode.language_model_weight={args.lm_weight}",
            ]
        t0 = time.time()
        res = subprocess.run(cmd, capture_output=True, text=True, cwd=tmp)
        elapsed = time.time() - t0
    if res.returncode != 0:
        sys.stderr.write(res.stderr)
        sys.exit(res.returncode)

    # Output lines: "<img_id> <confidence> <text>"; the text may be empty.
    preds = {}
    for line in res.stdout.splitlines():
        parts = line.split(" ", 2)
        if len(parts) < 2 or parts[0] not in ids:
            continue
        preds[parts[0]] = (float(parts[1]), parts[2] if len(parts) == 3 else "")

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as fh:
        for i in ids:
            if i in preds:
                conf, text = preds[i]
                fh.write(json.dumps({"id": i, "text": text, "confidence": conf}, ensure_ascii=False) + "\n")
    print(f"{len(preds)}/{len(ids)} lines decoded in {elapsed:.0f} s ({1000 * elapsed / max(len(ids), 1):.0f} ms/line) -> {args.out}")


if __name__ == "__main__":
    main()
