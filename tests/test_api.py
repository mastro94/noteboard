import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool

import services.db_service as dbs
from sqlalchemy import create_engine

# una sola connessione: il DB in memoria deve sopravvivere tra le richieste
dbs.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
dbs.SessionLocal.configure(bind=dbs.engine)

import main  # noqa: E402
from controllers import write_auth  # noqa: E402


@pytest.fixture
def client():
    dbs.Base.metadata.drop_all(dbs.engine)
    dbs.Base.metadata.create_all(dbs.engine)
    return TestClient(main.app)


def login(client, monkeypatch, email, verified=True):
    monkeypatch.setattr(write_auth, "verify_firebase_token",
                        lambda t: {"email": email, "email_verified": verified})
    r = client.post("/auth/firebase", json={"id_token": "x"})
    return r


def auth(client, monkeypatch, email):
    r = login(client, monkeypatch, email)
    assert r.status_code == 200, r.text
    h = {"Authorization": f"Bearer {r.json()['token']}"}
    return h, client.get("/boards", headers=h).json()[0]["id"]


def test_login_richiede_email_verificata_e_crea_board(client, monkeypatch):
    assert login(client, monkeypatch, "anna@x.it", verified=False).status_code == 403
    h, bid = auth(client, monkeypatch, "anna@x.it")
    assert client.get("/boards", headers=h).json()[0]["title"] == "My Board"
    auth(client, monkeypatch, "ANNA@x.it")  # stesso utente, nessuna seconda board
    assert len(client.get("/boards", headers=h).json()) == 1


def test_errori_nel_formato_del_fe_e_token_falsi(client, monkeypatch):
    import jwt
    fake = jwt.encode({"uid": 1}, "change-jwt-secret", algorithm="HS256")
    r = client.get("/me", headers={"Authorization": f"Bearer {fake}"})
    assert r.status_code == 401 and r.json() == {"message": "Unauthorized"}
    assert client.post("/auth/register", json={}).status_code in (404, 405)


def test_task_con_tag_e_assegnatario_non_perso(client, monkeypatch):
    h, bid = auth(client, monkeypatch, "anna@x.it")
    me = client.get("/me", headers=h).json()["id"]
    tag = client.post("/tags", headers=h, json={"board_id": str(bid), "name": "casa", "color": "#ff0000"}).json()
    r = client.post("/tasks", headers=h, json={"board_id": str(bid), "title": "Spesa", "tag_ids": [tag["id"]],
                                               "assignee_id": me, "priority": "HIGH"})
    assert r.status_code == 201, r.text
    t = r.json()
    assert [x["name"] for x in t["tags"]] == ["casa"] and t["assignee_id"] == me
    # drag tra colonne: PATCH senza assignee_id non deve toglierlo
    t = client.patch(f"/tasks/{t['id']}?board_id={bid}", headers=h, json={"status": "done", "order_index": 0}).json()
    assert t["status"] == "done" and t["assignee_id"] == me and t["tags"]
    t = client.patch(f"/tasks/{t['id']}?board_id={bid}", headers=h, json={"assignee_id": None, "tag_ids": []}).json()
    assert t["assignee_id"] is None and t["tags"] == []
    assert client.delete(f"/tags/{tag['id']}?board_id={bid}", headers=h).status_code == 204
    assert client.delete(f"/tasks/{t['id']}?board_id={bid}", headers=h).status_code == 204
    assert client.get(f"/tasks?board_id={bid}", headers=h).json() == []


def test_board_altrui_vietata_e_utenti_board(client, monkeypatch):
    ha, bid = auth(client, monkeypatch, "anna@x.it")
    hb, _ = auth(client, monkeypatch, "bruno@x.it")
    assert client.get(f"/tasks?board_id={bid}", headers=hb).status_code == 403
    assert client.post("/tasks", headers=hb, json={"board_id": bid, "title": "x"}).status_code == 403
    users = client.get(f"/boards/{bid}/users", headers=ha).json()
    assert [(u["email"], u["role"]) for u in users] == [("anna@x.it", "admin")]


def test_elimina_board_cancella_task_e_tag(client, monkeypatch):
    h, first = auth(client, monkeypatch, "anna@x.it")
    bid = client.post("/boards", headers=h, json={"title": "Seconda"}).json()["id"]
    tag = client.post("/tags", headers=h, json={"board_id": bid, "name": "t"}).json()
    client.post("/tasks", headers=h, json={"board_id": bid, "title": "x", "tag_ids": [tag["id"]]})
    assert client.delete(f"/boards/{bid}", headers=h).status_code == 204
    from schemas.tag import Tag, TaskTag
    from schemas.task import Task
    db = dbs.SessionLocal()
    assert db.query(Task).count() == db.query(Tag).count() == db.query(TaskTag).count() == 0
    db.close()


def test_verifica_token_firebase_rifiuta_firme_e_audience_sbagliate(monkeypatch):
    import jwt
    from cryptography.hazmat.primitives.asymmetric import rsa
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    monkeypatch.setattr(write_auth._jwks, "get_signing_key_from_jwt", lambda t: type("K", (), {"key": key.public_key()}))
    now = int(__import__("time").time())
    claims = {"aud": write_auth.PROJECT_ID, "iss": f"https://securetoken.google.com/{write_auth.PROJECT_ID}",
              "sub": "u1", "iat": now, "exp": now + 60, "email": "a@x.it", "email_verified": True}
    ok = jwt.encode(claims, key, algorithm="RS256")
    assert write_auth.verify_firebase_token(ok)["email"] == "a@x.it"
    for bad in ({**claims, "aud": "altro-progetto"}, {**claims, "exp": now - 10}):
        with pytest.raises(jwt.InvalidTokenError):
            write_auth.verify_firebase_token(jwt.encode(bad, key, algorithm="RS256"))
    other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    with pytest.raises(jwt.InvalidSignatureError):
        write_auth.verify_firebase_token(jwt.encode(claims, other, algorithm="RS256"))
