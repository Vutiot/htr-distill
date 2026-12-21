"""Normalisation ladder: CER/WER at increasingly lenient levels.

Each level adds one step to the previous one, so the difference between two consecutive
levels is the share of the error that step explains:

- ``raw``: NFC and whitespace collapsing only (the headline number);
- ``typo``: typographic variants unified (curly quotes and apostrophes, dashes, non-breaking
  and thin spaces, ellipsis, ``« »``) and spaces around punctuation removed
  (``Gambetta ,`` = ``Gambetta,``, ``l' assurance`` = ``l'assurance``);
- ``nocase``: + lowercase;
- ``nopunct``: + punctuation and symbols turned into spaces (this is the historical
  ``normalized`` level of :mod:`htr_distill.evaluate`);
- ``noaccent``: + accents stripped (``é`` = ``e``).

Dataset conventions (``--conventions popp``) are applied on both sides from ``typo`` on:
for the POPP census tables the ditto forms (``d°``, ``do``, ``dito``, ``idem``, ``"``) are
mapped to one token, so writing ``do`` for ``d°`` is not an error, and the dot after a
short abbreviation is dropped (``ch.`` = ``ch``, ``S.P.`` = ``S P``): the dots are often on the
page but the ground truth never transcribes them. For RIMES
(``--conventions rimes``) the ``¤`` / ``¤{written/correct`` markers are removed and the
written form is kept. ``typo`` also folds ligatures (``œ`` = ``oe``) and superscript digits. ``?`` doubt marks and
the missing abbreviation dots (``ch`` vs ``ch.``) are already neutralised by ``nopunct``.

    python -m htr_distill.normalize --level nopunct --conventions popp results/popp_test/x.jsonl
    python -m htr_distill.normalize --level typo --text "Gambetta , 57000 METZ"
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from .metrics import Normalizer, raw

LEVELS = ("raw", "typo", "nocase", "nopunct", "noaccent")

_TYPO_MAP = str.maketrans(
    {
        "‘": "'", "’": "'", "‚": "'", "′": "'", "`": "'", "´": "'",
        "“": '"', "”": '"', "„": '"', "«": '"', "»": '"', "″": '"',
        "‐": "-", "‑": "-", "‒": "-", "–": "-", "—": "-", "−": "-",
        " ": " ", " ": " ", " ": " ", " ": " ", " ": " ",
        "​": "", "﻿": "",
        "œ": "oe", "Œ": "OE", "æ": "ae", "Æ": "AE",
        "²": "2", "³": "3", "¹": "1", "〃": '"',
    }
)
# Spaces before closing punctuation and after opening punctuation / apostrophes. Not
# before ? and !: POPP uses a leading "?" as a doubt mark on numbers ("D R ?18377").
_SPACE_BEFORE = re.compile(r"\s+([,.;:)\]}%])")
# A doubled apostrophe ('') is a ditto mark in POPP, not an elision: keep its space.
_SPACE_AFTER = re.compile(r"([(\[{]|(?<!')'(?!'))\s+")

CONVENTIONS: dict[str, tuple[tuple[str, str], ...]] = {
    "none": (),
    # regex -> replacement, applied with word boundaries that tolerate ° and "
    "popp": ((r"d°|do|dito|ditto|idem|\"|''", "d°"),),
    "rimes": (),
}
# Markers removed before the word-level conventions, without word boundaries. RIMES flags
# odd or misspelt words as ``¤word¤`` or ``¤{written/correct``: keep the written form.
_MARKERS: dict[str, tuple[tuple[str, str], ...]] = {
    # The POPP ground truth has no dot at all: drop it after words of 1 to 5 letters.
    "popp": ((r"(?<![^\W\d_])([^\W\d_]{1,5})\.", r"\1 "),),
    "rimes": ((r"¤?\{([^/{}¤\s]*)/[^{}¤\s]*¤?\{?", r"\1"), (r"[¤{}]", "")),
}


def typography(text: str) -> str:
    text = unicodedata.normalize("NFC", text).translate(_TYPO_MAP).replace("…", "...")
    text = " ".join(text.split())
    text = _SPACE_BEFORE.sub(r"\1", text)
    return _SPACE_AFTER.sub(r"\1", text)


def apply_conventions(text: str, name: str) -> str:
    for pattern, repl in _MARKERS.get(name, ()):
        text = re.sub(pattern, repl, text)
    for pattern, repl in CONVENTIONS[name]:
        text = re.sub(rf"(?<![\w°])(?:{pattern})(?![\w°])", repl, text, flags=re.IGNORECASE)
    return " ".join(text.split())


@dataclass(frozen=True)
class Level:
    name: str
    conventions: str = "none"

    def __post_init__(self):
        if self.name not in LEVELS:
            raise ValueError(f"unknown level {self.name!r}, expected one of {LEVELS}")
        if self.conventions not in CONVENTIONS:
            raise ValueError(f"unknown conventions {self.conventions!r}, expected one of {tuple(CONVENTIONS)}")

    def __call__(self, text: str) -> str:
        if self.name == "raw":
            return raw(text)
        text = apply_conventions(typography(text), self.conventions)
        i = LEVELS.index(self.name)
        if i == 1:
            return text
        return Normalizer(lowercase=True, strip_punct=i >= 3, strip_accents=i >= 4)(text)


def ladder(conventions: str = "none") -> list[tuple[str, Callable[[str], str]]]:
    return [(name, Level(name, conventions)) for name in LEVELS]


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("files", nargs="*", type=Path, help="JSONL files with a 'text' key (gt or predictions)")
    p.add_argument("--level", default="nopunct", choices=LEVELS)
    p.add_argument("--conventions", default="none", choices=tuple(CONVENTIONS))
    p.add_argument("--text", help="normalise this string instead of files")
    args = p.parse_args(argv)
    norm = Level(args.level, args.conventions)
    if args.text is not None:
        print(norm(args.text))
        return
    for path in args.files:
        with open(path, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    rec = json.loads(line)
                    rec["text"] = norm(rec.get("text") or "")
                    sys.stdout.write(json.dumps(rec, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
