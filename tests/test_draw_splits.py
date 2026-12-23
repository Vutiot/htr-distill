import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))
from draw_splits import ACCOUNT, draw  # noqa: E402


def test_pages_are_separate_and_account_is_capped():
    lines = [{"id": f"poissy_{p:03d}_{k:03d}", "page": f"{p:03d}"} for p in range(300) for k in range(50)]
    pilot = lines[::1000]
    test, train = draw(lines, pilot)
    page = lambda i: int(i.split("_")[1])  # noqa: E731
    assert len(test) == 220 and len(train) == len(set(train)) == 5000
    assert not {page(i) for i in test} & {page(i) for i in train}
    assert not {r["id"] for r in pilot} & set(train)
    assert not {int(r["page"]) for r in pilot} & {page(i) for i in test}
    for size in (200, 1000, 5000):
        assert sum(page(i) in ACCOUNT for i in train[:size]) == size // 5
