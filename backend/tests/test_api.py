from app.models import Queries

def test_health(client):
    r = client.get("/")
    assert r.status_code == 200
    assert r.json() == {"message": "API is running..."}


def test_create_user(client):
    r = client.post("/user", json={"name": "Connor", "email": "c@example.com"})
    assert r.status_code == 200
    assert r.json()["email"] == "c@example.com"


def test_duplicate_email_returns_409(client):
    payload = {"name": "Connor", "email": "c@example.com"}
    client.post("/user", json=payload)
    assert client.post("/user", json=payload).status_code == 409


def test_query_uses_injected_service(client):
    user = client.post("/user", json={"name": "C", "email": "a@b.com"}).json()
    r = client.post("/api", json={"query": "hello", "user_id": user["id"]})
    assert r.json() == {"answer": "This is a fake answer for testing."}


def test_query_unknown_user_returns_404(client):
    assert client.post("/api", json={"query": "hi", "user_id": 999}).status_code == 404

def test_query_stores_in_db(client, db_session):
    user = client.post("/user", json={"name": "C", "email": "c@example.com"}).json()
    r = client.post("/api", json={"query": "hello", "user_id": user["id"]})
    stored = db_session.query(Queries).one()
    assert stored.query == "hello"
    assert stored.user_id == user["id"]
    assert stored.answer == "This is a fake answer for testing."