# Runbook: teacher calibration and GPU baselines

Commands to run outside the dev container. Every script is resumable: if a run stops,
run the same command again. Send back (or commit) the files under `results/`.

## 0. Common setup (any machine)

```bash
git clone https://github.com/Vutiot/htr-distill && cd htr-distill
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
python -m htr_distill.data rimes popp belfort --splits test   # ~2 GB download for Belfort
```

## A. Teacher calibration with `claude -p` (no GPU; the machine where Claude Code is logged in)

The teacher is frozen (2026-12-22): `claude-opus-5-6`, default effort, prompt v1, 25 lines per call, which are
the script's defaults; Gemini 4 Carbon low (`--backend openrouter --model google/gemini-4-carbon --effort low`)
is the second reader. The CLI prints `unrecognized_model` for this id but serves it; the script warns if
Claude Code reports another model. See `results/teacher-variance.md`. Do not pass `--model`, `--effort`, `--prompt-version` or `--batch-size` for the project's annotations.

```bash
claude --version          # logged in with the subscription?
python scripts/teacher_annotate.py --split-dir data/popp/test --limit 50 \
    --out results/popp_test/teacher-claude-opus-5-5.jsonl                 # pilot: 2 calls
python -m htr_distill.evaluate data/popp/test/gt.jsonl \
    results/popp_test/teacher-claude-opus-5-5.jsonl --only-predicted
```

If the pilot looks right, run the full test sets (RIMES 778 lines ≈ 32 calls, POPP 479 ≈
20 calls, 25 lines per call):

```bash
python scripts/teacher_annotate.py --split-dir data/rimes/test --out results/rimes_test/teacher-claude-opus-5-5.jsonl
python scripts/teacher_annotate.py --split-dir data/popp/test  --out results/popp_test/teacher-claude-opus-5-5.jsonl
python -m htr_distill.evaluate data/rimes/test/gt.jsonl results/rimes_test/teacher-claude-opus-5-5.jsonl \
    --out results/rimes_test/teacher-claude-opus-5-5.metrics.json
python -m htr_distill.errors   data/rimes/test/gt.jsonl results/rimes_test/teacher-claude-opus-5-5.jsonl
```

When the usage limit is hit the script stops cleanly: rerun the same command later.
`*.meta.json` next to each output records model, prompt and dates; the script refuses to
mix two models or two prompts in one file.

Note on POPP: its ground truth follows census conventions (`d°`, single-letter column
codes, `?` for doubtful readings). Raw CER penalises the teacher for not knowing them; the
normalised CER and the error typology separate convention gaps from real misreadings.

## B. GPU baselines

### B1. Qwen3-VL-8B zero-shot

```bash
pip install -e ".[vlm]"     # plus a CUDA build of torch for the machine
# Quadro RTX 5000 (16 GB, Turing): 4-bit, fp16
python scripts/vlm_predict.py --model Qwen/Qwen3-VL-8B-Instruct --dtype float16 --load-in-4bit \
    --split-dir data/rimes/test --out results/rimes_test/qwen3-vl-8b-nf4-zeroshot.jsonl
# RTX 4090 (24 GB): bf16
python scripts/vlm_predict.py --model Qwen/Qwen3-VL-8B-Instruct --dtype bfloat16 \
    --split-dir data/rimes/test --out results/rimes_test/qwen3-vl-8b-zeroshot.jsonl
```

Repeat with `data/popp/test` and `data/belfort/test` (Belfort lines go up to 10,100 px:
`--max-width 2048` is the default cap). Start with `--limit 50` to read the ms/line figure
printed by the script, and report it: it sets the budget of the fine-tuning runs.

### B2. PyLaia retrained on RIMES (validates our training pipeline)

In the PyLaia environment (envs/pylaia.md, with a CUDA build of torch 1.13):

```bash
python -m htr_distill.data rimes --splits train validation
python scripts/pylaia_train.py --train-dir data/rimes/train --val-dir data/rimes/validation \
    --out models/pylaia-rimes-ours --gpus 1
python scripts/pylaia_predict.py --model-dir models/pylaia-rimes-ours \
    --checkpoint "experiment/<best>-lowest_va_cer.ckpt" --gpus 1 \
    --split-dir data/rimes/test --out results/rimes_test/pylaia-rimes-ours.jsonl
```

Target: CER close to Teklia's 4.5 % on RIMES test. Send back `models/pylaia-rimes-ours/run.json`
(training time) and `experiment/metrics.csv`.

## C. Poissy: the distillation curve

One 24 GB GPU, with both environments (`pip install -e ".[vlm]"`, and envs/pylaia.md with the cu117 builds). First
rebuild the training images (corpus/poissy/README.md; the download is slow on purpose), then:

```bash
python scripts/make_student_sets.py --train-dir data/poissy_train --out data/poissy_students
VLM_PY=python PYLAIA_ENV=.venv-pylaia bash scripts/run_poissy_students.sh
```

- Labels are the teacher's first 200, 1,000 and 5,000 readings; both students get the same lines.
- Qwen3-VL-8B: LoRA settings of the RIMES run, 12, 6 and 3 epochs. The final adapter is tested.
- PyLaia: starts from Teklia's RIMES model on whitened images, keeping the output weights of known characters
  (`scripts/pylaia_warm_start.py`). Early stopping on the 49 hand-checked pilot lines.
- The test set plays no part in training or in the choice of a checkpoint.
