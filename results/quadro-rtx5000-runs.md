# Runs on the Quadro RTX 5000 (16 GB, Turing, driver 595.99, CUDA 13.2), 2026-12-21

Environment: Python 3.12.3, torch 2.11.0+cu128, torchvision 0.26.0, transformers 5.27.1,
bitsandbytes 0.51.0. Qwen3-VL-8B-Instruct, NF4 4-bit (bitsandbytes), fp16 compute, default
batch size 8, `--max-width 2048`, `--max-new-tokens 160`, SDPA attention (no patch needed).

| Set | Lines | ms/line | Peak GPU memory |
|---|---|---|---|
| RIMES test | 778 (50 pilot + 728) | 425 (pilot, incl. warm-up) / 301 | 7.7 GB |
| POPP test | 479 | 804 | 7.7 GB |
| Belfort test, first 500 | 500 | 543 | 7.7 GB |

Peak GPU memory is the maximum of `nvidia-smi` sampled every 5 s over all three runs.
POPP is slow because of repetition loops (`- - - …` table cells up to 160 tokens on ~21
lines); Belfort has a few loops too (`r. r. …`, `1000…`, drift into Cyrillic).

Teacher pilot (`claude -p`, claude-opus-5-5, POPP test first 50 lines): 2 calls of 25
lines, 1.2 s/line, API-equivalent cost $1.88.
