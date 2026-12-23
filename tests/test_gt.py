import json

from htr_distill.data import read_gt


def test_lines_with_a_status_are_not_scored(tmp_path):
    rows = [{"id": "a", "text": "un"}, {"id": "b", "text": "", "status": "illegible"}]
    path = tmp_path / "gt.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))
    assert read_gt(path) == {"a": "un"}
