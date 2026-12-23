"""Train a PyLaia model from exported splits, with ground-truth or teacher labels.

Runs inside the PyLaia environment (envs/pylaia.md). Three steps:

1. write PyLaia's tables (``id c h a r <space> ...``) and the symbol table, from the
   train split's ``gt.jsonl`` or from any predictions JSONL (``--train-labels``, e.g. the
   teacher's annotations: that is the distillation setting);
2. ``pylaia-htr-create-model`` with the architecture of Teklia's pylaia-rimes;
3. ``pylaia-htr-train-ctc`` with early stopping on validation CER.

    python scripts/pylaia_train.py --train-dir data/rimes/train --val-dir data/rimes/validation \
        --out models/pylaia-rimes-ours --gpus 1

The validation split keeps its ground-truth labels, unless ``--val-labels`` is given (on an
unannotated fonds, validation labels also come from the teacher).
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

SPACE, CTC = "<space>", "<ctc>"

# Architecture of Teklia/pylaia-rimes (read from its `model` file).
CRNN_ARGS = [
    "--crnn.num_input_channels=1",
    "--crnn.cnn_num_features=[12,24,48,48]",
    "--crnn.cnn_kernel_size=[3,3,3,3]",
    "--crnn.cnn_stride=[1,1,1,1]",
    "--crnn.cnn_dilation=[1,1,1,1]",
    "--crnn.cnn_activation=[LeakyReLU,LeakyReLU,LeakyReLU,LeakyReLU]",
    "--crnn.cnn_poolsize=[2,2,0,2]",
    "--crnn.cnn_dropout=[0,0,0,0]",
    "--crnn.cnn_batchnorm=[true,true,true,true]",
    "--crnn.rnn_layers=3",
    "--crnn.rnn_units=256",
    "--crnn.rnn_dropout=0.5",
    "--crnn.rnn_type=LSTM",
    "--crnn.lin_dropout=0.5",
    "--adaptive_pooling=avgpool-16",
    "--fixed_input_height=128",
]


def read_labels(path: Path) -> dict[str, str]:
    out = {}
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                r = json.loads(line)
                out[r["id"]] = " ".join((r.get("text") or "").split())
    return out


def to_table(labels: dict[str, str]) -> str:
    rows = []
    for i, text in labels.items():
        if text:  # CTC cannot learn from an empty target
            rows.append(i + " " + " ".join(SPACE if c == " " else c for c in text))
    return "\n".join(rows) + "\n"


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--train-dir", type=Path, required=True)
    p.add_argument("--val-dir", type=Path, required=True)
    p.add_argument("--train-labels", type=Path, help="JSONL labels for training (default: train gt.jsonl)")
    p.add_argument("--val-labels", type=Path, help="JSONL labels for validation (default: val gt.jsonl)")
    p.add_argument("--limit", type=int, help="use only the first N training lines (learning curves)")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--gpus", type=int, default=0)
    p.add_argument("--batch-size", type=int, default=8)
    p.add_argument("--workers", type=int, default=8)
    p.add_argument("--max-epochs", type=int, default=200)
    p.add_argument("--patience", type=int, default=50, help="early stopping patience in epochs")
    p.add_argument("--lr", type=float, default=5e-4)
    p.add_argument("--init-model", type=Path, help="fine-tune this model folder (weights.ckpt, syms.txt)")
    p.add_argument("--augment", action="store_true")
    p.add_argument("--seed", type=int, default=74565)
    p.add_argument("--extra", nargs="*", default=[], help="extra arguments passed to pylaia-htr-train-ctc")
    args = p.parse_args()

    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    tr = read_labels(args.train_labels or args.train_dir / "gt.jsonl")
    if args.limit:
        tr = dict(list(tr.items())[: args.limit])
    va = read_labels(args.val_labels or args.val_dir / "gt.jsonl")
    # Image ids are "train_00012" / "validation_00012": no clash between the two folders.
    (out / "train.txt").write_text(to_table(tr), encoding="utf-8")
    (out / "val.txt").write_text(to_table(va), encoding="utf-8")
    chars = sorted({c for t in list(tr.values()) + list(va.values()) for c in t if c != " "})
    syms = [CTC] + chars + [SPACE]
    (out / "syms.txt").write_text("".join(f"{s} {k}\n" for k, s in enumerate(syms)), encoding="utf-8")
    print(f"{len(tr)} training lines, {len(va)} validation lines, {len(syms)} symbols -> {out}")

    common = [f"--common.train_path={out}", "--common.model_filename=model", "--common.experiment_dirname=experiment"]
    subprocess.run(
        ["pylaia-htr-create-model", str(out / "syms.txt"), *common, *CRNN_ARGS, "--logging.to_stderr_level=WARNING"],
        check=True,
    )
    init, env, program = [], dict(os.environ), ["pylaia-htr-train-ctc"]
    if args.init_model:
        (out / "experiment").mkdir(exist_ok=True)
        shutil.copy(args.init_model / "weights.ckpt", out / "experiment" / "init.ckpt")
        env["OLD_SYMS"] = str((args.init_model / "syms.txt").resolve())
        program = [sys.executable, str(Path(__file__).with_name("pylaia_warm_start.py"))]
        init = ["--train.pretrain=true", "--common.checkpoint=init.ckpt"]
    img_dirs = f"[{(args.train_dir / 'images').resolve()},{(args.val_dir / 'images').resolve()}]"
    cmd = [
        *program,
        str(out / "syms.txt"),
        img_dirs,
        str(out / "train.txt"),
        str(out / "val.txt"),
        *common,
        "--common.monitor=va_cer",
        f"--common.seed={args.seed}",
        f"--data.batch_size={args.batch_size}",
        f"--data.num_workers={args.workers}",  # PyLaia starts one per CPU core, every epoch
        "--data.color_mode=L",
        f"--optimizer.learning_rate={args.lr}",
        "--optimizer.name=RMSProp",
        f"--train.early_stopping_patience={args.patience}",
        f"--train.augment_training={'true' if args.augment else 'false'}",
        f"--trainer.max_epochs={args.max_epochs}",
        f"--trainer.gpus={args.gpus}",
        "--trainer.progress_bar_refresh_rate=0",
        "--logging.to_stderr_level=WARNING",
        f"--logging.filepath={out / 'train.log'}",
        *init,
        *args.extra,
    ]
    t0 = time.time()
    res = subprocess.run(cmd, env=env)
    elapsed = time.time() - t0
    if res.returncode == 0:  # run.json marks a complete run
        (out / "run.json").write_text(
            json.dumps({"cmd": cmd, "train_lines": len(tr), "val_lines": len(va), "seconds": round(elapsed)}, indent=2) + "\n"
        )
    ckpts = sorted((out / "experiment").glob("*.ckpt"))
    print(f"training finished in {elapsed / 3600:.2f} h; checkpoints: {[c.name for c in ckpts]}")
    sys.exit(res.returncode)


if __name__ == "__main__":
    main()
