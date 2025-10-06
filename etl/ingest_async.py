import os, asyncio, anyio
from typing import List, Tuple
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy import select
import structlog

from api.db import SessionLocal
from api.models import MarketData, Ticker
from .sources import fetch_price_yahoo_snapshot

log = structlog.get_logger()

TICKERS = [t.strip().upper() for t in os.getenv("TICKERS", "AAPL,MSFT,TSLA").split(",") if t.strip()]
POLL_SECONDS = int(os.getenv("POLL_SECONDS", "30"))
CONCURRENCY = int(os.getenv("FETCH_CONCURRENCY", "5"))

def ensure_ticker(db: Session, symbol: str) -> Ticker:
    t = db.execute(select(Ticker).where(Ticker.symbol == symbol)).scalar_one_or_none()
    if t:
        return t
    t = Ticker(symbol=symbol)
    db.add(t)
    db.commit()
    db.refresh(t)
    return t

async def fetch_one(ticker: str) -> Tuple[str, object, object]:
    price, ts = await anyio.to_thread.run_sync(fetch_price_yahoo_snapshot, ticker)
    return ticker, price, ts

async def fetch_all(tickers: List[str]) -> List[Tuple[str, object, object]]:
    sem = asyncio.Semaphore(CONCURRENCY)
    async def _w(t: str):
        async with sem:
            return await fetch_one(t)
    return await asyncio.gather(*[_w(t) for t in tickers])

def write_batch(rows: List[Tuple[str, object, object]]):
    db: Session = SessionLocal()
    try:
        for symbol, price, ts in rows:
            t = ensure_ticker(db, symbol)
            db.add(MarketData(ticker_id=t.id, price=price, ts=ts))
        db.commit()
    except IntegrityError:
        db.rollback()
    finally:
        db.close()

async def run_once():
    rows = await fetch_all(TICKERS)
    await anyio.to_thread.run_sync(write_batch, rows)
    log.info("etl_cycle_complete", tickers=len(TICKERS), rows=len(rows))

async def main():
    while True:
        await run_once()
        await asyncio.sleep(POLL_SECONDS)

if __name__ == "__main__":
    asyncio.run(main())
