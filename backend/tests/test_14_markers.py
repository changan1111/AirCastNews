"""Live markers: shared notes on moments in a recording. They never cut anything."""
import pytest
from fastapi.testclient import TestClient

from app.main import app
from .conftest import login, rec_id


def client(user):
    c = TestClient(app)
    login(c, user)
    return c


def test_add_list_delete_and_rules():
    ed1, ed2, adm, appr = client("ed1"), client("ed2"), client("admin1"), client("appr")
    a = rec_id("chunk_a.mxf")
    assert TestClient(app).get("/api/markers?recording_id=%d" % a).status_code == 401
    r = ed1.post("/api/markers", json={"recording_id": a, "tc": "10:00:12:05", "note": "  goal  "})
    assert r.status_code == 201, r.text
    mid = r.json()["id"]
    items = appr.get("/api/markers?recording_id=%d" % a).json()["items"]                    # everyone signed in can read them
    assert any(x["id"] == mid and x["note"] == "goal" and x["tc"] == "10:00:12:05" for x in items)
    assert appr.post("/api/markers", json={"recording_id": a, "tc": "10:00:12:05"}).status_code == 403      # only editors write
    assert ed1.post("/api/markers", json={"recording_id": a, "tc": "bad"}).status_code == 422
    assert ed1.post("/api/markers", json={"recording_id": a, "tc": "10:00:12:05", "note": "x" * 201}).status_code == 422
    assert ed1.post("/api/markers", json={"recording_id": 999999, "tc": "10:00:12:05"}).status_code == 404
    assert ed2.delete("/api/markers/%d" % mid).status_code == 404                              # someone else's marker
    assert ed1.delete("/api/markers/%d" % mid).status_code == 200
    m2 = ed1.post("/api/markers", json={"recording_id": a, "tc": "10:00:20:00", "note": "second"}).json()["id"]
    assert adm.delete("/api/markers/%d" % m2).status_code == 200                               # an administrator may remove any
    assert ed1.delete("/api/markers/%d" % m2).status_code == 404
