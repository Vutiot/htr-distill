#!/usr/bin/env bash
# Download Teklia's pylaia-rimes model (MIT) into models/pylaia-rimes.
set -euo pipefail
dest=${1:-models/pylaia-rimes}
mkdir -p "$dest"
for f in model weights.ckpt syms.txt tokens.txt lexicon.txt language_model.arpa.gz; do
  curl -sfL -o "$dest/$f" "https://huggingface.co/Teklia/pylaia-rimes/resolve/main/$f"
done
echo "pylaia-rimes -> $dest"
