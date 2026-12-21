# PyLaia environment

PyLaia 1.1.2 pins Python 3.9-3.10, torch 1.13 and pytorch-lightning 1.4, so it lives in its
own environment. Recipe tested on 21 Dec 2026 (CPU; for a GPU drop the `+cpu` suffixes and
the extra index, or use the cu117 index):

```bash
uv venv -p 3.10 .venv-pylaia
VIRTUAL_ENV=.venv-pylaia uv pip install --index-strategy unsafe-best-match \
    pylaia==1.1.2 "torch==1.13.1+cpu" "torchvision==0.14.1+cpu" "torchaudio==0.13.1+cpu" \
    --extra-index-url https://download.pytorch.org/whl/cpu \
    "setuptools<70" pip pyarrow pillow "numpy<2"
```

Two gotchas:
- `setuptools<70`: torchmetrics 0.7 imports `pkg_resources`.
- `pip` must be installed in the venv: PyLaia runs `python -m pip freeze` at start-up
  (uv venvs ship without pip).

The `htr_distill` package itself (data, metrics) also imports with Python 3.10, so the
export and evaluation commands can run from either environment.
