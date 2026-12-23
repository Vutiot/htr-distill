#!/usr/bin/env bash
# Train and test both students on Poissy at 200, 1,000 and 5,000 teacher lines (one 24 GB GPU).
# Safe to run again: finished runs are skipped, an interrupted VLM run resumes from its last checkpoint.
#
#   VLM_PY=python PYLAIA_ENV=.venv-pylaia bash scripts/run_poissy_students.sh
#
# Epochs shrink as the set grows, so that the smallest run still takes a few hundred steps.
# The test set is only read once a model is trained; nothing is chosen on it.
set -euo pipefail
VLM_PY=${VLM_PY:-python}
PYLAIA_ENV=${PYLAIA_ENV:-.venv-pylaia}
MODEL=${MODEL:-Qwen/Qwen3-VL-8B-Instruct}
D=data/poissy_students
OUT=results/poissy_test
export USE_HUB_KERNELS=0 TOKENIZERS_PARALLELISM=false
mkdir -p "$OUT" logs

vlm_test() { # name, extra arguments
  "$VLM_PY" scripts/vlm_predict.py --model "$MODEL" --dtype bfloat16 --split-dir "$D/${SPLIT:-test}" \
    --out "$OUT/$1.jsonl" "${@:2}" 2>&1 | tee -a "logs/$1.log"
}

vlm_test qwen3-vl-8b-zeroshot
# Does whitening the paper help the VLM too, as it does PyLaia? Zero-shot only: the LoRA runs keep the colour images.
SPLIT=test_white vlm_test qwen3-vl-8b-zeroshot-white
for run in 200:12 1000:6 5000:3; do
  n=${run%:*} epochs=${run#*:} name=qwen3-vl-8b-poissy-$n
  if [ ! -d "checkpoints/$name/final" ]; then
    "$VLM_PY" scripts/vlm_finetune.py --model "$MODEL" --train-dir "$D/train" --val-dir "$D/val" \
      --train-labels "$D/labels-$n.jsonl" --epochs "$epochs" --gradient-checkpointing \
      --out "checkpoints/$name" 2>&1 | tee -a "logs/$name.log"
  fi
  vlm_test "$name" --adapter "checkpoints/$name/final"
done

export PATH="$PWD/$PYLAIA_ENV/bin:$PATH"
[ -f models/pylaia-rimes/weights.ckpt ] || bash scripts/get_pylaia_rimes.sh
pylaia_test() { # name, model folder, checkpoint
  [ -f "$OUT/$1.jsonl" ] || "$PYLAIA_ENV/bin/python" scripts/pylaia_predict.py --model-dir "$2" --checkpoint "$3" \
    --gpus 1 --split-dir "$D/test_white" --out "$OUT/$1.jsonl" 2>&1 | tee -a "logs/$1.log"
}
pylaia_test pylaia-rimes-white models/pylaia-rimes weights.ckpt
for n in 200 1000 5000; do
  name=pylaia-poissy-$n
  if [ ! -f "models/$name/run.json" ]; then
    "$PYLAIA_ENV/bin/python" scripts/pylaia_train.py --train-dir "$D/train_white" --val-dir "$D/val_white" \
      --train-labels "$D/labels-$n.jsonl" --init-model models/pylaia-rimes --patience 20 --gpus 1 \
      --out "models/$name" 2>&1 | tee -a "logs/$name.log"
  fi
  # The best checkpoint on the pilot lines: the lowest validation CER, the earliest epoch if equal.
  best=$("$PYLAIA_ENV/bin/python" - "models/$name/experiment/metrics.csv" <<'PY'
import csv, sys
rows = [r for r in csv.DictReader(open(sys.argv[1])) if r["va_cer"]]
print(min(rows, key=lambda r: (float(r["va_cer"]), int(r["epoch"])))["epoch"])
PY
)
  pylaia_test "$name" "models/$name" "experiment/epoch=$best-lowest_va_cer.ckpt"
done
echo "All runs finished."
