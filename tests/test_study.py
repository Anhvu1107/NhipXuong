import csv
import json

from factory.api import ROOT
from scripts.report import chart, summary
from scripts.study import FIXTURES, PENALTIES, rows


def test_fixed_study_design():
    data = json.loads(FIXTURES.read_text(encoding="utf8"))
    with (ROOT / "docs/study.csv").open(encoding="utf8") as fp:
        results = list(csv.DictReader(fp))
    assert len(data) == 24 and len(results) == 216
    for d in data:
        group = [r for r in results if int(r["size"]) == d["size"] and int(r["seed"]) == d["seed"]]
        assert len(group) == 9
        assert {r["policy"] for r in group if r["penalty"] == "15"} == {
            "edd",
            "spt",
            "repair",
            "cost",
            "late_jobs",
        }
        assert {int(r["penalty"]) for r in group if r["policy"] == "cost"} == set(PENALTIES)
        assert len({int(r["duration_n"]) for r in group}) == 1
    assert chart(results) == (ROOT / "docs/tradeoff.svg").read_text(encoding="utf8")
    assert summary([r for r in results if r["policy"] == "spt"])["size"] == 200


def test_study_executes_on_same_history():
    data = json.loads(FIXTURES.read_text(encoding="utf8"))
    observed = list(rows(data[:1], 100))
    assert len(observed) == 9
    assert all(r["duration_n"] > 0 and r["abs_error"] >= abs(r["signed_error"]) for r in observed)
