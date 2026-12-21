import pytest

from htr_distill.batching import IGNORE, answer_labels, epoch_batches, select_subset


def test_subsets_are_nested_and_deterministic():
    recs = [{"id": f"train_{i:05d}"} for i in range(100)]
    small, big = select_subset(recs, 10, seed=1), select_subset(recs[::-1], 40, seed=1)
    assert len(small) == 10 and len(big) == 40
    assert {r["id"] for r in small} <= {r["id"] for r in big}
    assert select_subset(recs, 10, seed=2) != small
    assert len(select_subset(recs, None)) == 100


def test_epoch_batches_cover_everything_once():
    sizes = [(i * 37) % 101 for i in range(103)]
    b0 = epoch_batches(sizes, 8, epoch=0)
    assert sorted(i for b in b0 for i in b) == list(range(103))
    assert b0 == epoch_batches(sizes, 8, epoch=0)
    assert b0 != epoch_batches(sizes, 8, epoch=1)


def test_answer_labels_masks_prompt_and_padding():
    H, END, PAD = [1, 2, 3], 9, 0
    ids = [1, 7, 7, END, 5, *H, 40, 41, END, 5, PAD, PAD]
    assert answer_labels(ids, H, END) == [IGNORE] * 8 + [40, 41, END] + [IGNORE] * 3
    with pytest.raises(ValueError):
        answer_labels([1, 2, 4], H, END)
