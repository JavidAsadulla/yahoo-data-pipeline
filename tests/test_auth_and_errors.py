from fastapi.testclient import TestClient
from api.main import app

client = TestClient(app)

def test_token_and_protected_call():
    # get a token
    r = client.post("/token", params={"username": "qa", "role": "user"})
    assert r.status_code == 200
    token = r.json()["access_token"]
    # call a protected endpoint with it
    r2 = client.post("/tickers/", headers={"Authorization": f"Bearer {token}"},
                     json={"symbol": "QQQQ", "name": "Quad", "sector": "Test"})
    assert r2.status_code in (200, 409)

def test_bad_role_for_token():
    r = client.post("/token", params={"username": "qa", "role": "superadmin"})
    assert r.status_code == 400
    assert "role must be 'user' or 'admin'" in r.text

def test_missing_ticker_returns_404_on_market_create():
    r = client.post("/token", params={"username": "qa", "role": "user"})
    token = r.json()["access_token"]
    body = {"symbol": "NOPE", "price": "1.000000", "ts": "2025-01-01T00:00:00Z"}
    r2 = client.post("/data/", headers={"Authorization": f"Bearer {token}"}, json=body)
    assert r2.status_code == 404
