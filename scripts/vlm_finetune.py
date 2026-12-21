"""LoRA fine-tuning of a Qwen VLM on line images, with the prompt of ``vlm_predict.py``.

    python scripts/vlm_finetune.py --train-dir data/rimes/train --val-dir data/rimes/validation \
        --out checkpoints/qwen3-vl-8b-rimes

- The loss covers the answer tokens only (transcription + end of turn).
- ``--train-labels`` takes any JSONL with ``id`` and ``text`` (teacher labels) in place of
  ``<train-dir>/gt.jsonl``; ``--limit`` trains on a random nested subset (learning curves).
- Resumable: rerun the same command and it continues from the last checkpoint.
  ``--stop-after`` ends early without changing the schedule, so a pilot is the beginning
  of the full run.

Written in ``--out``: ``config.json``, ``log.jsonl`` (loss, s/step, memory, validation CER),
``step_*/`` (adapter + optimizer), ``best/`` and ``final/`` (adapters, for
``vlm_predict.py --adapter``).
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
import time
from pathlib import Path

import torch
from peft import LoraConfig, PeftModel, get_peft_model
from PIL import Image
from torch.utils.data import DataLoader, Dataset
from transformers import AutoModelForImageTextToText, AutoProcessor
from vlm_predict import PROMPT, resize

from htr_distill.batching import IGNORE, answer_labels, epoch_batches, select_subset
from htr_distill.data import read_jsonl
from htr_distill.metrics import edit_distance, raw

LM_TARGETS = r".*language_model.*\.(q_proj|k_proj|v_proj|o_proj|gate_proj|up_proj|down_proj)"
VISION_TARGETS = r".*visual\.blocks.*\.(qkv|proj|linear_fc1|linear_fc2)"
# Arguments that define the run: a resume with other values is refused.
RUN_KEYS = ("model", "train_labels", "limit", "epochs", "batch_size", "lr", "rank", "alpha", "dropout",
            "no_vision_lora", "max_width", "seed", "warmup")  # fmt: skip


class Lines(Dataset):
    """One item = one processed batch, so the image work is done in the loader workers."""

    def __init__(self, records, batches, image_dir: Path, processor, max_width: int):
        self.records, self.batches = records, batches
        self.image_dir, self.processor, self.max_width = image_dir, processor, max_width
        tok = processor.tokenizer
        self.header = tok("<|im_start|>assistant\n")["input_ids"]
        self.end_id = tok.convert_tokens_to_ids("<|im_end|>")

    def __len__(self):
        return len(self.batches)

    def __getitem__(self, i):
        recs = [self.records[j] for j in self.batches[i]]
        images = [resize(Image.open(self.image_dir / f"{r['id']}.png").convert("RGB"), self.max_width) for r in recs]
        texts = []
        for r in recs:
            user = {"role": "user", "content": [{"type": "image"}, {"type": "text", "text": PROMPT}]}
            head = self.processor.apply_chat_template([user], tokenize=False, add_generation_prompt=True)
            texts.append(head + raw(r["text"]) + "<|im_end|>")
        batch = self.processor(text=texts, images=images, return_tensors="pt", padding=True)
        batch["labels"] = torch.tensor([answer_labels(s, self.header, self.end_id) for s in batch["input_ids"].tolist()])
        return dict(batch)


def answer_loss(model, batch) -> tuple[torch.Tensor, int]:
    """Mean cross-entropy on the answer tokens; the LM head runs on those positions only."""
    labels = batch.pop("labels")[:, 1:]
    full = model.get_base_model()
    hidden = full.model(**batch, use_cache=False).last_hidden_state[:, :-1]
    keep = labels != IGNORE
    logits = full.lm_head(hidden[keep]).float()
    return torch.nn.functional.cross_entropy(logits, labels[keep]), int(keep.sum())


def to_gpu(batch):
    return {k: v.cuda(non_blocking=True) for k, v in batch.items()}


@torch.inference_mode()
def validate(model, processor, records, image_dir, args) -> dict:
    """Greedy transcription of the validation lines: corpus CER (raw)."""
    model.eval()
    processor.tokenizer.padding_side = "left"
    user = {"role": "user", "content": [{"type": "image"}, {"type": "text", "text": PROMPT}]}
    head = processor.apply_chat_template([user], tokenize=False, add_generation_prompt=True)
    records = sorted(records, key=lambda r: r["width"])
    errors = chars = exact = 0
    t0 = time.time()
    for b in range(0, len(records), args.eval_batch_size):
        recs = records[b : b + args.eval_batch_size]
        images = [resize(Image.open(image_dir / f"{r['id']}.png").convert("RGB"), args.max_width) for r in recs]
        inputs = processor(text=[head] * len(recs), images=images, return_tensors="pt", padding=True).to("cuda")
        with torch.autocast("cuda", dtype=torch.bfloat16):
            out = model.generate(**inputs, max_new_tokens=160, do_sample=False)
        hyps = processor.batch_decode(out[:, inputs["input_ids"].shape[1] :], skip_special_tokens=True)
        for r, h in zip(recs, hyps):
            ref, h = raw(r["text"]), raw(h)
            errors += edit_distance(ref, h)
            chars += len(ref)
            exact += ref == h
    processor.tokenizer.padding_side = "right"
    model.train()
    return {"val_cer": errors / chars, "val_exact": exact / len(records), "val_lines": len(records),
            "val_s": round(time.time() - t0, 1)}  # fmt: skip


def save_checkpoint(model, opt, state: dict, out: Path, keep: int) -> None:
    dest, tmp = out / f"step_{state['step']:06d}", out / "tmp_checkpoint"
    shutil.rmtree(tmp, ignore_errors=True)
    model.save_pretrained(tmp)
    torch.save({"optimizer": opt.state_dict(), "rng": torch.get_rng_state(), "cuda_rng": torch.cuda.get_rng_state(), **state},
               tmp / "trainer.pt")  # fmt: skip
    shutil.rmtree(dest, ignore_errors=True)
    tmp.rename(dest)  # a checkpoint is complete as soon as it has its final name
    for old in sorted(out.glob("step_*"))[:-keep]:
        shutil.rmtree(old)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--model", default="Qwen/Qwen3-VL-8B-Instruct")
    p.add_argument("--train-dir", type=Path, default=Path("data/rimes/train"), help="split folder (images/ and gt.jsonl)")
    p.add_argument("--train-labels", type=Path, help="JSONL with id and text; default <train-dir>/gt.jsonl")
    p.add_argument("--val-dir", type=Path, default=Path("data/rimes/validation"))
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--limit", type=int, help="train on a random subset of N lines")
    p.add_argument("--epochs", type=float, default=3)
    p.add_argument("--batch-size", type=int, default=8)
    p.add_argument("--lr", type=float, default=1e-4)
    p.add_argument("--warmup", type=int, default=50, help="linear warm-up steps, then cosine decay")
    p.add_argument("--rank", type=int, default=16)
    p.add_argument("--alpha", type=int, default=32)
    p.add_argument("--dropout", type=float, default=0.05)
    p.add_argument("--no-vision-lora", action="store_true", help="LoRA on the language model only")
    p.add_argument("--max-width", type=int, default=2048)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--stop-after", type=int, help="stop at this step (pilot); the schedule is unchanged")
    p.add_argument("--save-every", type=int, default=200)
    p.add_argument("--keep", type=int, default=2, help="checkpoints kept, besides best/ and final/")
    p.add_argument("--eval-every", type=int, default=400)
    p.add_argument("--eval-lines", type=int, default=300, help="validation lines during training (all at the end)")
    p.add_argument("--eval-batch-size", type=int, default=16)
    p.add_argument("--log-every", type=int, default=10)
    p.add_argument("--workers", type=int, default=6)
    p.add_argument("--gradient-checkpointing", action="store_true", help="less memory, slower")
    args = p.parse_args()

    # --- data and schedule (all recomputable, nothing to restore)
    widths = {r["id"]: r["width"] for r in read_jsonl(args.train_dir / "gt.jsonl")}
    labels = read_jsonl(args.train_labels or args.train_dir / "gt.jsonl")
    train = [{"id": r["id"], "text": r["text"], "width": widths[r["id"]]} for r in labels if raw(r["text"])]
    if len(train) < len(labels):
        print(f"{len(labels) - len(train)} lines with an empty label skipped")
    train = select_subset(train, args.limit, args.seed)
    val = read_jsonl(args.val_dir / "gt.jsonl")
    val_small = select_subset(val, args.eval_lines, args.seed)
    per_epoch = math.ceil(len(train) / args.batch_size)
    total = math.ceil(args.epochs * per_epoch)
    batches = []
    for epoch in range(math.ceil(args.epochs)):
        batches += epoch_batches([r["width"] for r in train], args.batch_size, epoch, args.seed)
    batches = batches[:total]

    def lr_at(step: int) -> float:
        if step < args.warmup:
            return args.lr * (step + 1) / args.warmup
        return args.lr * 0.5 * (1 + math.cos(math.pi * (step - args.warmup) / max(1, total - args.warmup)))

    args.out.mkdir(parents=True, exist_ok=True)
    config = {k: v if v is None or isinstance(v, (int, float, str)) else str(v) for k, v in vars(args).items()}
    config |= {"n_train": len(train), "steps_per_epoch": per_epoch, "total_steps": total, "prompt": PROMPT}
    cfg_path = args.out / "config.json"
    checkpoints = sorted(args.out.glob("step_*"))
    if checkpoints:
        before = json.loads(cfg_path.read_text())
        changed = [k for k in (*RUN_KEYS, "train_dir", "n_train") if before.get(k) != config[k]]
        if changed:
            raise SystemExit(f"{args.out} holds another run (different {', '.join(changed)}): use another --out")
    cfg_path.write_text(json.dumps(config, indent=2))
    print(f"{len(train)} lines, {per_epoch} steps/epoch, {total} steps in all", flush=True)

    # --- model
    torch.manual_seed(args.seed)
    processor = AutoProcessor.from_pretrained(args.model)
    processor.tokenizer.padding_side = "right"
    base = AutoModelForImageTextToText.from_pretrained(args.model, dtype=torch.bfloat16, device_map={"": 0})
    if checkpoints:
        model = PeftModel.from_pretrained(base, checkpoints[-1], is_trainable=True)
    else:
        targets = LM_TARGETS if args.no_vision_lora else f"({LM_TARGETS}|{VISION_TARGETS})"
        model = get_peft_model(base, LoraConfig(r=args.rank, lora_alpha=args.alpha, lora_dropout=args.dropout,
                                                target_modules=targets, task_type="CAUSAL_LM"))  # fmt: skip
    if args.gradient_checkpointing:
        model.enable_input_require_grads()
        model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
    model.print_trainable_parameters()
    model.train()
    params = [q for q in model.parameters() if q.requires_grad]
    opt = torch.optim.AdamW(params, lr=args.lr, weight_decay=0.01, fused=True)

    step, best = 0, float("inf")
    if checkpoints:
        state = torch.load(checkpoints[-1] / "trainer.pt", map_location="cpu", weights_only=True)
        opt.load_state_dict(state["optimizer"])
        torch.set_rng_state(state["rng"])
        torch.cuda.set_rng_state(state["cuda_rng"])
        step, best = state["step"], state["best"]
        print(f"resumed from {checkpoints[-1]}", flush=True)

    log = open(args.out / "log.jsonl", "a", encoding="utf-8")

    def record(**row):
        log.write(json.dumps(row) + "\n")
        log.flush()
        print(row, flush=True)

    # --- training
    end = min(total, args.stop_after or total)
    loader = iter(DataLoader(Lines(train, batches[step:end], args.train_dir / "images", processor, args.max_width),
                             batch_size=None, num_workers=args.workers, pin_memory=True))  # fmt: skip
    torch.cuda.reset_peak_memory_stats()
    t0, n0, losses, wait = time.time(), step, [], 0.0
    saved = step
    while step < end:
        t = time.time()
        batch = to_gpu(next(loader))
        wait += time.time() - t
        for g in opt.param_groups:
            g["lr"] = lr_at(step)
        with torch.autocast("cuda", dtype=torch.bfloat16):
            loss, _ = answer_loss(model, batch)
        loss.backward()
        norm = torch.nn.utils.clip_grad_norm_(params, 1.0)
        opt.step()
        opt.zero_grad(set_to_none=True)
        losses.append(loss.detach())
        step += 1
        if step % args.log_every == 0 or step == end:
            mean = torch.stack(losses).mean().item()
            if not math.isfinite(mean):
                raise SystemExit(f"loss is {mean} at step {step}: stopping (last checkpoint: step {saved})")
            dt = time.time() - t0
            record(step=step, epoch=round(step / per_epoch, 3), loss=round(mean, 4), lr=lr_at(step - 1),
                   grad_norm=round(norm.item(), 3), s_per_step=round(dt / (step - n0), 3),
                   data_wait_s=round(wait / (step - n0), 3), peak_gib=round(torch.cuda.max_memory_reserved() / 2**30, 1))  # fmt: skip
            t0, n0, losses, wait = time.time(), step, [], 0.0
        if step % args.eval_every == 0 and step < total:
            scores = validate(model, processor, val_small, args.val_dir / "images", args)
            record(step=step, **scores)
            if scores["val_cer"] < best:
                best = scores["val_cer"]
                model.save_pretrained(args.out / "best")
            t0 = time.time()
        if step % args.save_every == 0 or step == end:
            save_checkpoint(model, opt, {"step": step, "best": best}, args.out, args.keep)
            saved = step
            t0 = time.time()

    if step >= total:
        model.save_pretrained(args.out / "final")
        record(step=step, final=True, **validate(model, processor, val, args.val_dir / "images", args))


if __name__ == "__main__":
    main()
