"""Cumulative normalisation levels, to split CER into convention gaps and real misreadings.

Each level applies everything of the levels before it. Reporting CER at every level
shows where the errors go: a model whose CER drops a lot from ``raw`` to ``conventions``
mostly disagrees with the dataset's transcription rules, not with the handwriting.

=============  ==========================================================================
level          what is folded
=============  ==========================================================================
raw            NFC, whitespace collapsed (always applied)
unicode        typographic variants: curly quotes and apostrophes, dashes, ellipsis,
               non-breaking spaces, ligatures (œ → oe), superscript digits
conventions    the dataset's own markers and abbreviations (profile, see PROFILES)
case           lowercase
punct          punctuation and symbols become spaces (French elisions split: l'assurance
               → l assurance)
accents        accents removed
=============  ==========================================================================

Profiles encode transcription rules read from the ground truth of each dataset:

- ``popp``: ditto marks are written ``d°``, ``"`` or ``''`` → one token ``"``; ``!`` and
  ``?`` stuck before the last columns are annotation markers → removed;
  ``ditto``/``do``/``id``/``〃`` from a model also map to ``"``.
- ``rimes``: ``¤word¤`` and ``¤{written/correct`` mark words the writer misspelt or
  that are odd → keep the written form, drop the markers.
- ``none``: nothing at this level (new fonds until its rules are written down).
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable

LEVELS = ("raw", "unicode", "conventions", "case", "punct", "accents")

_UNICODE_MAP = str.maketrans(
    {
        "\u2019": "'",  # ’
        "\u2018": "'",  # ‘
        "\u02bc": "'",  # ʼ
        "\u00b4": "'",  # ´
        "`": "'",
        "\u201c": '"',  # “
        "\u201d": '"',  # ”
        "\u201e": '"',  # „
        "\u00ab": '"',  # «
        "\u00bb": '"',  # »
        "\u2013": "-",  # –
        "\u2014": "-",  # —
        "\u2010": "-",
        "\u2011": "-",
        "\u2212": "-",  # minus
        "\u00a0": " ",
        "\u202f": " ",
        "\u2009": " ",
        "\u0153": "oe",  # œ
        "\u0152": "OE",
        "\u00e6": "ae",
        "\u00c6": "AE",
        "\u00b2": "2",
        "\u00b3": "3",
        "\u00b9": "1",
        "\u2070": "0",
        "\u2026": "...",
        "\u3003": '"',  # 〃 ditto mark
    }
)


def _nfc_ws(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).split())


def unicode_fold(text: str) -> str:
    return _nfc_ws(_nfc_ws(text).translate(_UNICODE_MAP))


# --------------------------------------------------------------------------- profiles

_POPP_DITTO = re.compile(r"(?<!\S)(?:d°|d\.?o\.?|do|ditto|id\.?|''|\")(?!\S)", re.IGNORECASE)


def _popp(text: str) -> str:
    text = re.sub(r"[!?]", " ", text)
    text = _POPP_DITTO.sub('"', _nfc_ws(text))
    return _nfc_ws(text)


_RIMES_CORR = re.compile(r"¤?\{([^/{}¤\s]*)/[^{}¤\s]*¤?\{?")


def _rimes(text: str) -> str:
    text = _RIMES_CORR.sub(r"\1", text)
    text = re.sub(r"[¤{}]", "", text)
    return _nfc_ws(text)


PROFILES: dict[str, Callable[[str], str]] = {"none": lambda t: t, "popp": _popp, "rimes": _rimes}


def guess_profile(path: str) -> str:
    p = str(path).lower()
    for name in ("popp", "rimes"):
        if name in p:
            return name
    return "none"


# --------------------------------------------------------------------------- levels

_PUNCT = ("P", "S")


def _punct(text: str) -> str:
    return _nfc_ws("".join(" " if unicodedata.category(c)[0] in _PUNCT else c for c in text))


def _accents(text: str) -> str:
    d = unicodedata.normalize("NFD", text)
    return unicodedata.normalize("NFC", "".join(c for c in d if unicodedata.category(c) != "Mn"))


def normalizer(level: str, profile: str = "none") -> Callable[[str], str]:
    """Return the function applying every step up to and including ``level``."""
    if level not in LEVELS:
        raise ValueError(f"unknown level {level!r}, expected one of {LEVELS}")
    conv = PROFILES[profile]
    steps: list[Callable[[str], str]] = [_nfc_ws]
    for name, fn in (
        ("unicode", unicode_fold),
        ("conventions", lambda t: _nfc_ws(conv(t))),
        ("case", str.lower),
        ("punct", _punct),
        ("accents", _accents),
    ):
        if LEVELS.index(name) > LEVELS.index(level):
            break
        steps.append(fn)

    def apply(text: str) -> str:
        for fn in steps:
            text = fn(text)
        return text

    return apply


def main(argv: list[str] | None = None) -> None:
    """Show a line at every level: ``python -m htr_distill.normalize popp "d° Jean ?18377"``."""
    import argparse

    p = argparse.ArgumentParser(description=main.__doc__)
    p.add_argument("profile", choices=sorted(PROFILES))
    p.add_argument("text")
    args = p.parse_args(argv)
    for level in LEVELS:
        print(f"{level:>12}: {normalizer(level, args.profile)(args.text)}")


if __name__ == "__main__":
    main()
