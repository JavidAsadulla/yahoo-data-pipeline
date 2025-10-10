from fastapi.testclient import TestClient
from api.main import app
from api.auth import create_token

client = TestClient(app)

def bearer(role="user"):
    return {"Authorization": f"Bearer {create_token('tester', role=role)}"}

def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"

def test_list_default_seeded_tickers():
    r = client.get("/tickers/")
    assert r.status_code == 200
    data = r.json()
    # should be seeded with 10 by startup
    assert isinstance(data, list)
    assert len(data) >= 10
    symbols = {t["symbol"] for t in data}
    for s in ["AAPL","MSFT","TSLA","AMZN","GOOGL","META","NVDA","NFLX","ORCL","IBM"]:
        assert s in symbols

def test_create_ticker_requires_auth():
    r = client.post("/tickers/", json={"symbol": "ZZZQ", "name": "Zed", "sector": "Test"})
    assert r.status_code in (401, 403)

def test_create_ticker_ok_and_conflict():
    # create once
    r1 = client.post("/tickers/", headers=bearer("user"),
                     json={"symbol": "ZZZQ", "name": "Zed", "sector": "Test"})
    assert r1.status_code in (200, 409)
    # create again -> conflict
    r2 = client.post("/tickers/", headers=bearer("user"),
                     json={"symbol": "ZZZQ", "name": "Zed", "sector": "Test"})
    assert r2.status_code == 409

def test_market_crud_happy_path():
    # create a market row for an existing seeded ticker
    payload = {"symbol": "AAPL", "price": "199.123456", "ts": "2025-01-01T10:00:00Z"}
    r = client.post("/data/", headers=bearer("user"), json=payload)
    assert r.status_code in (200, 409)  # 409 if re-run
    if r.status_code == 200:
        mid = r.json()["id"]
        # update it
        r2 = client.put(f"/data/{mid}", headers=bearer("user"),
                        json={"price": "200.000000"})
        assert r2.status_code == 200
        assert r2.json()["price"] == "200.000000"

def test_market_list_with_pagination_and_filters():
    # Ensure at least one row exists (may already exist from ETL)
    payload = {"symbol": "MSFT", "price": "300.000001", "ts": "2025-01-01T12:00:00Z"}
    client.post("/data/", headers=bearer("user"), json=payload)

    r = client.get("/data/MSFT", params={"limit": 1, "offset": 0})
    assert r.status_code == 200
    data = r.json()
    assert isinstance(data, list)
    assert len(data) <= 1

    r2 = client.get("/data/MSFT", params={
        "date_from": "2024-12-31T00:00:00Z",
        "date_to": "2025-12-31T23:59:59Z",
        "limit": 50, "offset": 0
    })
    assert r2.status_code == 200
    assert isinstance(r2.json(), list)

def test_delete_requires_admin():
    # create a row to try deleting
    payload = {"symbol": "NVDA", "price": "500.000000", "ts": "2025-01-01T00:00:00Z"}
    r = client.post("/data/", headers=bearer("user"), json=payload)
    if r.status_code == 200:
        mid = r.json()["id"]
        # deleting as user should fail
        r_del_user = client.delete(f"/data/{mid}", headers=bearer("user"))
        assert r_del_user.status_code == 403
        # deleting as admin should pass
        r_del_admin = client.delete(f"/data/{mid}", headers=bearer("admin"))
        assert r_del_admin.status_code == 200
