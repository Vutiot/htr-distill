"""Zero-shot (or LoRA fine-tuned) line transcription with a Qwen VLM, written as JSONL.

Resumable: lines already present in ``--out`` are skipped, and every prediction is
appended as soon as it is produced, so an interrupted run on a rented GPU loses nothing.

    python scripts/vlm_predict.py --model Qwen/Qwen3-VL-8B-Instruct \
        --split-dir data/rimes/test --out results/rimes_test/qwen3-vl-8b-zeroshot.jsonl

Turing GPUs (Quadro RTX 5000, 16 GB) have no bf16 and cannot hold an 8B model in fp16:
pass ``--dtype float16 --load-in-4bit`` there. On a 24 GB RTX 4090, bf16 fits.
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import torch
from PIL import Image
from transformers import AutoModelForImageTextToText, AutoProcessor

PROMPT = (
    "Transcribe the handwritten text in this image exactly as written, character by "
    "character. Keep the original spelling, abbreviations, punctuation and capitalisation; "
    "do not correct, expand or modernise anything. Output only the transcription, on one line."
)


def resize(im: Image.Image, max_width: int) -> Image.Image:
    """Cap very wide lines (Belfort goes up to 10,100 px) while keeping the aspect ratio."""
    if im.width <= max_width:
        return im
    h = max(28, round(im.height * max_width / im.width))
    return im.resize((max_width, h), Image.LANCZOS)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--model", required=True, help="HF id or local path of the base model")
    p.add_argument("--adapter", help="optional LoRA adapter folder")
    p.add_argument("--split-dir", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--limit", type=int)
    p.add_argument("--batch-size", type=int, default=8)
    p.add_argument("--max-width", type=int, default=2048)
    p.add_argument("--max-new-tokens", type=int, default=160)
    p.add_argument("--dtype", default="auto", choices=["auto", "bfloat16", "float16", "float32"])
    p.add_argument("--prompt", default=PROMPT)
    p.add_argument(
        "--load-in-4bit",
        action="store_true",
        help="NF4 quantisation (bitsandbytes): an 8B model in fp16 does not fit in 16 GB",
    )
    args = p.parse_args()

    gt = [json.loads(l) for l in open(args.split_dir / "gt.jsonl", encoding="utf-8") if l.strip()]
    if args.limit:
        gt = gt[: args.limit]
    done = set()
    if args.out.exists():
        done = {json.loads(l)["id"] for l in open(args.out, encoding="utf-8") if l.strip()}
    todo = [r["id"] for r in gt if r["id"] not in done]
    print(f"{len(done)} lines already done, {len(todo)} to go")
    if not todo:
        return

    dtype = "auto" if args.dtype == "auto" else getattr(torch, args.dtype)
    kwargs = {}
    if args.load_in_4bit:
        from transformers import BitsAndBytesConfig

        compute = torch.float16 if args.dtype in ("auto", "float16") else getattr(torch, args.dtype)
        kwargs["quantization_config"] = BitsAndBytesConfig(
            load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=compute, bnb_4bit_use_double_quant=True
        )
    model = AutoModelForImageTextToText.from_pretrained(args.model, dtype=dtype, device_map="auto", **kwargs)
    if args.adapter:
        from peft import PeftModel

        model = PeftModel.from_pretrained(model, args.adapter)
    model.eval()
    processor = AutoProcessor.from_pretrained(args.model)
    processor.tokenizer.padding_side = "left"

    args.out.parent.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    with open(args.out, "a", encoding="utf-8") as fh:
        for b in range(0, len(todo), args.batch_size):
            ids = todo[b : b + args.batch_size]
            images = [resize(Image.open(args.split_dir / "images" / f"{i}.png").convert("RGB"), args.max_width) for i in ids]
            messages = [
                [{"role": "user", "content": [{"type": "image"}, {"type": "text", "text": args.prompt}]}] for _ in ids
            ]
            texts = [processor.apply_chat_template(m, tokenize=False, add_generation_prompt=True) for m in messages]
            inputs = processor(text=texts, images=images, return_tensors="pt", padding=True).to(model.device)
            with torch.inference_mode():
                out = model.generate(**inputs, max_new_tokens=args.max_new_tokens, do_sample=False)
            gen = processor.batch_decode(out[:, inputs["input_ids"].shape[1] :], skip_special_tokens=True)
            for i, text in zip(ids, gen):
                text = " ".join(text.strip().splitlines()).strip()
                fh.write(json.dumps({"id": i, "text": text}, ensure_ascii=False) + "\n")
            fh.flush()
            n = b + len(ids)
            print(f"{n}/{len(todo)} lines, {1000 * (time.time() - t0) / n:.0f} ms/line", flush=True)
    if torch.cuda.is_available():
        print(f"peak GPU memory: {torch.cuda.max_memory_reserved() / 2**30:.1f} GiB reserved")


if __name__ == "__main__":
    main()
