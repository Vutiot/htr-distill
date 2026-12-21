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
