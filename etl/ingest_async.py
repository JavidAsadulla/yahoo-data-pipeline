import asyncio
import os
import structlog
from sqlalchemy import select

from api.db import get_session, ensure_schema
from api.models import Ticker, Market, Base
from .sources import fetch_latest_price

log = structlog.get_logger()

DEFAULT_TICKERS = "AAPL,MSFT,TSLA,AMZN,GOOGL,META,NVDA,NFLX,ORCL,IBM"

POLL_SECONDS = int(os.getenv("POLL_SECONDS", "30"))
CONCURRENCY = int(os.getenv("FETCH_CONCURRENCY", "5"))
TICKERS = [s.strip().upper() for s in os.getenv("TICKERS", DEFAULT_TICKERS).split(",") if s.strip()]

def ingest_symbol(symbol: str):
    price, ts = fetch_latest_price(symbol)
    if price is None or ts is None:
        log.warning("no_price", symbol=symbol)
        return
    with get_session() as s:
        ticker = s.execute(select(Ticker).where(Ticker.symbol == symbol)).scalar_one_or_none()
        if not ticker:
            ticker = Ticker(symbol=symbol)
            s.add(ticker)
            s.flush()
        row = Market(ticker_id=ticker.id, price=price, ts=ts)
        try:
            s.add(row)
            s.flush()
            log.info("ingested", symbol=symbol, price=str(price), ts=ts.isoformat())
        except Exception as e:
            s.rollback()
            log.warning("ingest_conflict", symbol=symbol, err=str(e))

async def run_loop():
    log.info("etl_start", tickers=TICKERS, poll_seconds=POLL_SECONDS)
    sem = asyncio.Semaphore(CONCURRENCY)
    while True:
        async def worker(sym: str):
            async with sem:
                await asyncio.to_thread(ingest_symbol, sym)
        await asyncio.gather(*[worker(sym) for sym in TICKERS])
        await asyncio.sleep(POLL_SECONDS)

if __name__ == "__main__":
    ensure_schema()
    with get_session() as s:
        Base.metadata.create_all(bind=s.bind)
    asyncio.run(run_loop())
