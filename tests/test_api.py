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


def test_restart_delta_replay_and_export(tmp_path):
    db = tmp_path / "multi.db"
    c = TestClient(make_app(db))
    p = c.get("/api/example").json()
    r = c.post("/api/runs", json={"problem": p, "priority": "late_jobs"}).json()
    for machine, at, d in [("C1", 5, 30), ("C2", 10, 15), ("C1", 17, 30)]:
        r = c.post(
            "/api/runs/" + r["id"] + "/incident",
            json={
                "incident": {"machine": machine, "at": at, "duration": d},
                "penalty": 50,
                "priority": "late_jobs",
            },
        ).json()
    url = "/api/runs/" + r["id"]
    c = TestClient(make_app(db))
    recover = c.get(url + "/replay").json()
    assert len(recover["steps"]) == 4
    assert recover["verified"] and recover["plan"] == r["result"]["optimized"]
    assert (
        c.post(
            url + "/incident", json={"incident": {"machine": "U1", "at": 12, "duration": 5}}
        ).status_code
        == 409
    )
    for mode in ("cost", "late_jobs", "spt", "edd", "repair"):
        rows = list(
            csv.DictReader(
                io.StringIO(c.get(url + "/schedule.csv?policy=" + mode).content.decode("utf-8-sig"))
            )
        )
        assert rows
        for row in rows:
            end = int(row["end_min"])
            start = int(row["start_min"])
            assert end - start == int(row["active_min"]) > 0
            assert row["machine"] != "C1" or start >= 47 or end <= 5
            assert row["machine"] != "C2" or start >= 25 or end <= 10


def test_read_legacy_payload(tmp_path):
    import json

    from factory.api import connect

    db = tmp_path / "legacy.db"
    c = TestClient(make_app(db))
    v = c.post("/api/runs", json={"problem": c.get("/api/example").json()}).json()
    v.pop("events")
    for key in ("shifts", "breaks", "maintenance"):
        v["problem"].pop(key)
    for key in (
        "spt",
        "repair",
        "late_first",
        "weighted_search",
        "elapsed_by_policy",
        "priority",
        "penalty",
    ):
        v["result"].pop(key)
    for key in ("optimized", "baseline"):
        for field in ("shifts", "switches"):
            v["result"][key]["metrics"].pop(field)
    with connect(db) as con:
        con.execute("DELETE FROM decisions")
        con.execute("UPDATE runs SET payload=?", (json.dumps(v),))
    url = "/api/runs/" + v["id"]
    assert c.get(url).json()["result"]["priority"] == "cost"
    assert c.get(url + "/replay").json()["verified"]
    new = c.post(
        url + "/incident", json={"incident": {"machine": "U1", "at": 30, "duration": 30}}
    ).json()
    assert c.get("/api/runs/" + new["id"] + "/replay").json()["verified"]
