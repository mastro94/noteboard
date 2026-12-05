import os

os.environ["JWT_SECRET"] = "test-secret"
os.environ["DB_URL"] = "sqlite://"  # in memoria

import jwt
import pytest

import app as m


@pytest.fixture
def client(monkeypatch):
    m.Base.metadata.drop_all(m.engine)
    m.Base.metadata.create_all(m.engine)
    return m.app.test_client()


def login(client, monkeypatch, email, verified):
    monkeypatch.setattr(m.fb_auth, "verify_id_token", lambda t: {"email": email, "email_verified": verified})
    return client.post("/auth/firebase", json={"id_token": "x"})


def test_account_esistente_richiede_email_verificata(client, monkeypatch):
    r = login(client, monkeypatch, "anna@x.it", True)
    assert r.status_code == 200
    uid = jwt.decode(r.json["token"], "test-secret", algorithms=["HS256"])["uid"]
    # stesso indirizzo registrato su Firebase da un altro, senza verifica: niente token
    assert login(client, monkeypatch, "anna@x.it", False).status_code == 403
    assert login(client, monkeypatch, "nuovo@x.it", False).status_code == 403
    assert m.SessionLocal().query(m.User).count() == 1
    r = login(client, monkeypatch, "ANNA@x.it", True)
    assert jwt.decode(r.json["token"], "test-secret", algorithms=["HS256"])["uid"] == uid


def test_token_firebase_invalido_non_espone_dettagli(client, monkeypatch):
    def boom(t):
        raise ValueError("segreto interno")
    monkeypatch.setattr(m.fb_auth, "verify_id_token", boom)
    r = client.post("/auth/firebase", json={"id_token": "x"})
    assert r.status_code == 401 and b"segreto interno" not in r.data


def test_endpoint_password_rimossi_e_token_falsi_rifiutati(client):
    assert client.post("/auth/register", json={}).status_code in (404, 405)
    fake = jwt.encode({"uid": 1}, "change-jwt-secret", algorithm="HS256")
    assert client.get("/me", headers={"Authorization": f"Bearer {fake}"}).status_code == 401
