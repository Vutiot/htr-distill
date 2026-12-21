"""Deterministic subsets, batches and label masks for the VLM fine-tuning.

No torch here: everything is a pure function of its arguments, which is what makes a
training run resumable (the batch of step N can be recomputed) and testable.
"""

from __future__ import annotations

import random
from collections.abc import Sequence

IGNORE = -100


def select_subset(records: Sequence[dict], limit: int | None, seed: int = 0) -> list[dict]:
    """A random subset of ``limit`` records, for learning curves.

    Subsets are nested: with the same seed, the 500-line subset is inside the 1000-line
    one, so two points of a curve differ only by the added lines.
    """
    records = sorted(records, key=lambda r: r["id"])
    if limit is None or limit >= len(records):
        return records
    random.Random(seed).shuffle(records)
    return sorted(records[:limit], key=lambda r: r["id"])


def epoch_batches(sizes: Sequence[float], batch_size: int, epoch: int, seed: int = 0, window: int = 32) -> list[list[int]]:
    """Shuffled batches of indices for one epoch, grouping lines of similar size.

    Indices are shuffled, sorted by size inside windows of ``window`` batches (less
    padding), then the batches are shuffled. Every index appears exactly once.
    """
    rng = random.Random(seed * 1_000_003 + epoch)
    order = list(range(len(sizes)))
    rng.shuffle(order)
    span = batch_size * window
    batches = []
    for s in range(0, len(order), span):
        chunk = sorted(order[s : s + span], key=lambda i: sizes[i])
        batches += [chunk[b : b + batch_size] for b in range(0, len(chunk), batch_size)]
    rng.shuffle(batches)
    return batches


def answer_labels(ids: Sequence[int], header: Sequence[int], end_id: int) -> list[int]:
    """Labels for one sequence: the answer after the last ``header`` up to ``end_id`` included.

    Everything else (prompt, image tokens, trailing newline, padding) is ``IGNORE``.
    """
    ids, header = list(ids), list(header)
    k = len(header)
    for start in range(len(ids) - k, -1, -1):
        if ids[start : start + k] == header:
            break
    else:
        raise ValueError("assistant header not found in the sequence")
    first = start + k
    stop = ids.index(end_id, first) + 1
    return [IGNORE] * first + ids[first:stop] + [IGNORE] * (len(ids) - stop)
