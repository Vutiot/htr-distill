# htr-distill

*Distilling a frontier model's handwriting transcriptions into a small offline model: small VLM vs PyLaia on unannotated French archives.*

An archive receives a handwritten fonds nobody has transcribed. Instead of paying
transcribers, it can have a large model annotate training lines, then train a small model
that runs offline. **Can that small model read the fonds, and from how many lines?** We
compare two students, a LoRA-fine-tuned ~8B VLM and PyLaia, trained on Claude's
transcriptions. See [BRIEF.md](BRIEF.md) (French) for the full plan and
[docs/literature.md](docs/literature.md) for related work. Notable findings for the blog post are collected in
[docs/blog-notes.md](docs/blog-notes.md) (in French): add to it at every step.

## Status

| Step | State |
|---|---|
| 1. Reproduce PyLaia and a VLM on RIMES / POPP / Belfort | data pipeline, metrics, PyLaia inference done; VLM zero-shot script done and smoke-tested (2B, CPU), 8B GPU runs to do |
| 2. Calibrate the teacher (Claude, `claude -p`) | done: `claude-opus-5-6` through Claude Code, default effort, prompt v1, 25 lines per call, frozen on 2026-12-22; Gemini 4 Carbon low as second reader (see [results/teacher-calibration.md](results/teacher-calibration.md) and [results/teacher-variance.md](results/teacher-variance.md)). Fun fact: the author was beta-testing Opus 5.6, which probably explains why the Claude Code runs labelled Opus 5.5 on 21 December read like Opus 5.6; comparing runs showed it before the reason was known. |
| 3. Choose and segment a new unannotated fonds | done: papers of the Poissy town hall, 1869-1888 (see [corpus/poissy/README.md](corpus/poissy/README.md)) |
| 4. Distillation curve (200 / 1,000 / 5,000 lines) | done: see [results/poissy-students.md](results/poissy-students.md) |

## Main result: Poissy

Trained on 5,000 lines read by Opus 5.6, with no human transcription, Qwen3-VL-8B gets 16.8 % of the words wrong on a new
archive (41.3 % before training) and PyLaia 36.9 % (81.4 % before). Opus itself is at 4.8 %.

![Words wrong against training lines](results/poissy-curve.png)

## Results on public test sets

Test sets, corpus-level CER/WER in %, 95 % bootstrap CI over lines. "raw" keeps case and
punctuation; "normalized" lowercases and drops punctuation.

| Model | Test set | Lines | CER raw | WER raw | CER norm. | WER norm. | Published |
|---|---|---:|---:|---:|---:|---:|---|
| pylaia-rimes, no LM | RIMES | 778 | 4.32 [3.54, 5.20] | 15.25 [13.88, 16.76] | 3.87 | 12.21 | 4.53 / 15.06 |
| pylaia-rimes, 6-gram LM | RIMES | 778 | 3.37 [2.60, 4.27] | 10.55 [9.28, 11.92] | 2.91 | 7.70 | 3.47 / 10.20 |
| pylaia-rimes, no LM | POPP (out of domain) | 479 | 95.29 | 99.97 | 94.73 | 99.75 | – |

- The published RIMES numbers fall inside our confidence intervals: the data export and the
  metrics match Teklia's pipeline. The small CER gap is plausibly re-encoding (parquet JPEG
  → PNG) and minor differences in how whitespace and word tokens are counted.
- The RIMES model does not transfer to POPP at all: it outputs a few characters per line
  (grey census forms with ruled columns vs clean white letters). Out of domain, PyLaia has to
  be trained on the target fonds, which is exactly the distillation setting.
- CPU latency (4 cores): 64 ms/line greedy, 565 ms/line with the LM.

VLM smoke test on CPU (Qwen3-VL-2B-Instruct, zero-shot, fp32, ~7 s/line), first 50 test lines
only, compared with PyLaia on the same lines:

| Model | Test set (first 50 lines) | CER raw | WER raw |
|---|---|---:|---:|
| pylaia-rimes, no LM | RIMES | 1.45 [0.84, 2.18] | 7.18 |
| Qwen3-VL-2B zero-shot | RIMES | 4.16 [2.55, 6.08] | 13.37 |
| pylaia-rimes, no LM | POPP | 95.89 | 100.00 |
| Qwen3-VL-2B zero-shot | POPP | 38.82 [33.90, 44.04] | 77.17 |

This only checks that the VLM script works; 50 lines is too few to conclude. The 8B runs
on the full test sets need a GPU.

Raw predictions and metric reports are in [`results/`](results/). Files named
`*.first50.*` cover the first 50 lines only (score them with `--only-predicted`).

## Layout

```
src/htr_distill/   data.py (download/export Teklia datasets), metrics.py, evaluate.py, errors.py
scripts/           teacher_annotate.py, pylaia_train.py, pylaia_predict.py, vlm_predict.py, get_pylaia_rimes.sh
envs/              environment notes (PyLaia needs its own Python 3.10 env)
results/<set>/     <model>.jsonl predictions and <model>.metrics.json reports
docs/              runbook (teacher and GPU runs), literature check, notes for the blog post
tests/             metric tests (pytest)
```

## Reproduce

```bash
pip install -e ".[dev]"            # main env (data, metrics); add [vlm] for the VLM script
python -m htr_distill.data rimes popp belfort --splits test   # -> data/<set>/test/{images,gt.jsonl}
pytest

# PyLaia (separate env, see envs/pylaia.md)
scripts/get_pylaia_rimes.sh
python scripts/pylaia_predict.py --model-dir models/pylaia-rimes \
    --split-dir data/rimes/test --out results/rimes_test/pylaia-rimes.jsonl [--language-model]

# VLM zero-shot (GPU; --dtype float16 on Turing)
python scripts/vlm_predict.py --model Qwen/Qwen3-VL-8B-Instruct \
    --split-dir data/rimes/test --out results/rimes_test/qwen3-vl-8b-zeroshot.jsonl

python -m htr_distill.evaluate data/rimes/test/gt.jsonl results/rimes_test/pylaia-rimes.jsonl \
    [--compare other.jsonl] [--lexicon words.txt] --out report.json
```

Line ids are `{split}_{index:05d}` in the order of Teklia's parquet files, so every
prediction file can be joined to the ground truth. A line missing from a prediction file
counts as an empty transcription.

## Metrics

- CER / WER: total edits over total reference characters (spaces included) / words.
- Error breakdown: substitution, deletion and insertion rates (characters), word insertion rate.
- Correction rate (with `--lexicon`): word substitutions where the output is a dictionary
  word and the reference is not. This is the VLM failure mode ("fixing" what it reads) that
  CER does not show.
- 95 % CI by bootstrap over lines; paired bootstrap test between two systems (`--compare`).

## License

Code: MIT. Teklia datasets and models: MIT (see their Hugging Face cards).
