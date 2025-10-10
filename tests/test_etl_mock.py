import types
from api.models import Ticker, Market
from api.db import get_session
from etl import ingest_async as etl_module

def test_ingest_symbol_with_mock(monkeypatch):
    # Mock price fetcher
    def fake_fetch(sym: str):
        from datetime import datetime, timezone
        return (1.234567, datetime(2025, 1, 1, 0, 0, tzinfo=timezone.utc))
    monkeypatch.setattr(etl_module, "fetch_latest_price", lambda s: fake_fetch(s))

    # Ensure ticker exists
    with get_session() as s:
        t = s.query(Ticker).filter(Ticker.symbol == "ORCL").one_or_none()
        if not t:
            t = Ticker(symbol="ORCL", name="Oracle", sector="Tech")
            s.add(t)
            s.flush()
            s.refresh(t)
        tid_before = t.id

    # Run ingestion once for "ORCL"
    etl_module.ingest_symbol("ORCL")

    # Row should exist (or be duplicate-safe)
    with get_session() as s:
        rows = s.query(Market).filter(Market.ticker_id == tid_before).all()
        assert len(rows) >= 1
