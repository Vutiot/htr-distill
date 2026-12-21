# Runs on the RunPod RTX 4090 (24 GB, driver 595.112, CUDA 13.2), 2026-12-21

Environment: Python 3.12.3, torch 2.11.0+cu128, transformers 5.27.1, peft 0.22.0.
Qwen3-VL-8B-Instruct in bf16 (no quantisation), batch size 8, `--max-width 2048`,
`--max-new-tokens 160`, SDPA, transformers hub kernels disabled (`USE_HUB_KERNELS=0`).

## Zero-shot, against the NF4 4-bit runs of the Quadro RTX 5000 (same lines, same settings)

| Set | Lines | CER raw NF4 | CER raw bf16 | CER normalised NF4 | CER normalised bf16 | ms/line NF4 (Quadro) | ms/line bf16 (4090) | Peak memory bf16 |
|---|---|---|---|---|---|---|---|---|
| RIMES test | 778 | 5.24 % | 4.58 % | 4.66 % | 3.91 % | 301 | 154 | 17.9 GiB |
| POPP test | 479 | 78.68 % | 55.62 % | 34.27 % | 28.25 % | 804 | 278 | 17.2 GiB |
| Belfort test, first 500 | 500 | 42.27 % | 33.78 % | 39.02 % | 30.95 % | 543 | 224 | 17.7 GiB |

Peak memory is `torch.cuda.max_memory_reserved`. A tiny smoke-test model shared the GPU
during part of the RIMES run, so its ms/line is slightly pessimistic.
Repetition loops still inflate POPP and Belfort: outputs longer than twice the reference
plus 20 characters are 12 lines in bf16 against 26 in NF4 on POPP, 7 against 8 on Belfort.

## LoRA fine-tuning on RIMES train (`scripts/vlm_finetune.py`)

10,188 lines, 3 epochs (3,822 steps), batch 8, LoRA rank 16 / alpha 32 on the language model
and the vision encoder, lr 1e-4 (50 warm-up steps, cosine), gradient checkpointing (without it
batch 8 runs out of memory). About 1.4-1.5 s/step, 19.9 GiB peak, about 1 h 45 in all with
validations. Final adapter, full validation (1,138 lines): CER 2.37 % raw.

| RIMES test, 778 lines | CER raw [95 % CI] | WER raw | CER normalised |
|---|---|---|---|
| PyLaia (Teklia) | 4.32 % [3.54, 5.20] | 15.25 % | 3.87 % |
| PyLaia + language model | 3.37 % [2.60, 4.27] | 10.55 % | 2.91 % |
| Qwen3-VL-8B zero-shot, bf16 | 4.58 % [3.66, 5.59] | 12.56 % | 3.91 % |
| **Qwen3-VL-8B + LoRA** | **2.05 % [1.31, 2.91]** | **5.50 %** | **1.75 %** |

Paired bootstrap LoRA - PyLaia+LM: -1.32 points [-1.59, -1.05]. Inference: 230 ms/line
(adapter not merged), 18.4 GiB.

Overlap check: 118 test lines have a text that also occurs in train (set phrases); no identical
image among those with the same width. The gain does not come from them: CER on the
660 other lines is 1.90 %.

Validation on the fixed 300-line subset levels off from step 1,600-2,000 (2.7-3.0 %, noise
included): 1.5 epochs would probably do nearly as well.

## RIMES adapter out of domain (POPP, Belfort): no transfer

Same adapter and settings as above, no training on these sets.

| Set | Lines | CER raw zero-shot -> LoRA | CER normalised zero-shot -> LoRA | Median line CER | Looping lines | CER without looping lines | ms/line |
|---|---|---|---|---|---|---|---|
| POPP test | 479 | 55.62 % -> 56.36 % | 28.25 % -> 45.03 % | 37.0 % -> 41.7 % | 12 -> 16 | 36.6 % -> 41.4 % | 581 |
| Belfort test, first 500 | 500 | 33.78 % -> 46.83 % | 30.95 % -> 40.75 % | 24.6 % -> 28.7 % | 7 -> 18 | 27.9 % -> 29.3 % | 591 |

Paired bootstrap LoRA - zero-shot, raw CER: POPP +0.74 points [-12.04, +12.92] (not
significant), Belfort +13.05 points [+3.85, +23.07]. Looping lines are outputs longer than
twice the reference plus 20 characters; each model is scored without its own looping lines,
so those two columns are not over exactly the same lines. On POPP the normalised CER rises
more than the raw one because the adapter loops on digits (`000...`), which normalisation
keeps, while the zero-shot model loops on dashes, which it strips.
