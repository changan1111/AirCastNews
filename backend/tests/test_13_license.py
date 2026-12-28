"""Activation: ClipStage-style keys tied to the Client ID; without one the API is locked."""
import base64
import json
from datetime import date, timedelta

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi.testclient import TestClient

from app import db, license as L
from app.main import app
from .conftest import login

K = Ed25519PrivateKey.generate()
PUB = base64.b64encode(K.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)).decode()


def reset():
    with db.conn() as c:
        c.execute("UPDATE license_state SET licence=NULL, installed_at=NULL, installed_by=NULL, last_seen=current_date WHERE id=1")


@pytest.fixture
def anon(monkeypatch):
    monkeypatch.setattr(L, "PUBLIC_KEY", PUB)
    reset()
    yield TestClient(app)
    reset()


def make(cid, days=None):
    e = (date.today() + timedelta(days=days)).isoformat() if days is not None else ""
    raw = json.dumps({"c": cid, "e": e, "f": []}).encode()
    b = lambda x: base64.urlsafe_b64encode(x).decode()
    return b(raw) + "." + b(K.sign(raw))


def test_locked_until_activated(anon):
    st = anon.get("/api/license/status").json()
    assert st["blocking"]
    admin = TestClient(app)
    login(admin, "admin1")
    assert admin.get("/api/publications").status_code == 403
    for bad in (make("0000-0000-0000-0000"), make(st["client_id"], -1), "x" * 40):
        assert anon.post("/api/license/activate", json={"licence": bad}).status_code == 422
    assert anon.post("/api/license/activate", json={"licence": make(st["client_id"])}).status_code == 200
    assert admin.get("/api/publications").status_code == 200
    assert anon.post("/api/license/activate", json={"licence": make(st["client_id"])}).status_code == 409


def test_expiry_and_renewal(anon):
    cid = anon.get("/api/license/status").json()["client_id"]
    admin = TestClient(app)
    login(admin, "admin1")
    r = admin.put("/api/admin/license", json={"licence": make(cid, 10)})
    assert r.json()["state"] == "expiring"
    with db.conn() as c:
        c.execute("UPDATE license_state SET last_seen=%s WHERE id=1", (date.today() + timedelta(days=11),))
    assert admin.get("/api/publications").status_code == 403
