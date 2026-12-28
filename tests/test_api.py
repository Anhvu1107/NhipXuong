import csv
import io

from fastapi.testclient import TestClient

from factory.api import make_app


def test_versions_and_export(tmp_path):
    db = tmp_path / "t.db"
    c = TestClient(make_app(db))
    example = c.get("/api/example").json()
    parent = c.post("/api/runs", json={"problem": example}).json()
    root = "/api/runs/" + parent["id"]
    event = {"incident": {"machine": "C1", "at": 5, "duration": 35}}
    child = c.post(root + "/incident", json=event)
    assert child.status_code == 201
    url = "/api/runs/" + child.json()["id"]
    c = TestClient(make_app(db))
    assert c.get(root).json() == parent
    assert c.get(url).json()["parent"] == parent["id"]
    assert len(c.get("/api/runs").json()) == 2
    assert c.post(url + "/incident", json=event).status_code == 409
    for baseline in ("true", "false"):
        body = c.get(url + "/schedule.csv?baseline=" + baseline).content.decode("utf-8-sig")
        rows = list(csv.DictReader(io.StringIO(body)))
        assert len(rows) == 1 + sum(len(j["steps"]) for j in example["jobs"])
        assert all(
            t["machine"] != "C1" or int(t["end_min"]) <= 5 or int(t["start_min"]) >= 40
            for t in rows
        )
    assert c.get("/api/runs/unknown").status_code == 404
    event["incident"]["machine"] = "X"
    assert c.post(root + "/incident", json=event).status_code == 422
    assert len(c.get("/api/runs").json()) == 2


def test_validation(tmp_path):
    c = TestClient(make_app(tmp_path / "t.db"))
    example = c.get("/api/example").json()
    for invalid in [0, 99999, True, "500"]:
        assert (
            c.post("/api/runs", json={"problem": example, "budget_ms": invalid}).status_code == 422
        )
    example["jobs"][0]["steps"][0]["times"] = {"U1": -10}
    assert c.post("/api/runs", json={"problem": example}).status_code == 422
    assert c.get("/api/runs").json() == []
