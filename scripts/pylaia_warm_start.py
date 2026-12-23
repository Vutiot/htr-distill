"""``pylaia-htr-train-ctc`` that keeps the output weights of the characters the old model already knows.

PyLaia's ``--train.pretrain`` draws a new last layer, so the model forgets which shape is which letter. Here the rows
of the characters shared by both symbol tables are copied back from the pretrained checkpoint; only new characters
start from random weights. Called by ``pylaia_train.py --init-model``, with the old symbol table in ``OLD_SYMS``.
"""

import os

import torch
from laia.common.loader import ModelLoader
from laia.scripts.htr import train_ctc
from laia.utils import SymbolsTable


def main() -> None:
    old_syms = SymbolsTable(os.environ["OLD_SYMS"])
    reset = ModelLoader.reset_parameters

    def reset_but_keep_known(syms, model, model_path, checkpoint_path, early_stopping_patience):
        old = torch.load(checkpoint_path, map_location="cpu")["state_dict"]
        path = reset(syms, model, model_path, checkpoint_path, early_stopping_patience)
        checkpoint = torch.load(path, map_location="cpu")
        weight, bias = (checkpoint["state_dict"][f"model.linear.{k}"] for k in ("weight", "bias"))
        kept = 0
        with torch.no_grad():
            for symbol, new_row in syms:
                if symbol in old_syms:
                    old_row = old_syms[symbol]
                    weight[new_row] = old["model.linear.weight"][old_row]
                    bias[new_row] = old["model.linear.bias"][old_row]
                    kept += 1
        torch.save(checkpoint, path)
        print(f"output layer: {kept} of {len(syms)} symbols kept from the pretrained model", flush=True)
        return path

    ModelLoader.reset_parameters = staticmethod(reset_but_keep_known)
    train_ctc.main()


if __name__ == "__main__":
    main()
