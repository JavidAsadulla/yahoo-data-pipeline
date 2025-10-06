from fastapi import FastAPI, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session
from sqlalchemy import select
from typing import List, Optional
from datetime import datetime
import anyio
import structlog
from prometheus_fastapi_instrumentator import Instrumentator

from .db import Base, engine, get_db, ensure_schema
from .models import MarketData, Ticker
from .schemas import (
    TickerCreate, TickerOut,
    MarketDataCreateBySymbol, MarketDataOut
)
from .auth import current_user, admin_required
from .logging_conf import setup_logging

log = structlog.get_logger()
app = FastAPI(
    title="Yahoo Data API",
    description="Async FastAPI service that stores and serves Yahoo Finance market data with JWT auth, validation, and metrics.",
)
instrumentator = Instrumentator()
instrumentator.instrument(app)

@app.on_event("startup")
def on_startup():
    setup_logging()
    ensure_schema()
    Base.metadata.create_all(bind=engine)
    instrumentator.expose(app, include_in_schema=False, endpoint="/metrics")
    log.info("startup_complete")

@app.middleware("http")
async def request_logger(request: Request, call_next):
    log.info("request_start", method=request.method, path=str(request.url.path))
    resp = await call_next(request)
    log.info("request_end", method=request.method, path=str(request.url.path), status=resp.status_code)
    return resp

@app.get("/health")
async def health():
    return {"ok": True}

# ---- Tickers ----
@app.post("/tickers/", response_model=TickerOut, dependencies=[Depends(current_user)])
async def create_ticker(payload: TickerCreate, db: Session = Depends(get_db)):
    def _work():
        existing = db.execute(select(Ticker).where(Ticker.symbol == payload.symbol)).scalar_one_or_none()
        if existing:
            return existing
        t = Ticker(**payload.model_dump())
        db.add(t)
        db.commit()
        db.refresh(t)
        return t
    return await anyio.to_thread.run_sync(_work)

@app.get("/tickers/", response_model=List[TickerOut])
async def list_tickers(db: Session = Depends(get_db)):
    def _work():
        return db.execute(select(Ticker).order_by(Ticker.symbol)).scalars().all()
    return await anyio.to_thread.run_sync(_work)

# ---- Market data create by symbol ----
@app.post("/data/", response_model=MarketDataOut, dependencies=[Depends(current_user)])
async def create_data_by_symbol(payload: MarketDataCreateBySymbol, db: Session = Depends(get_db)):
    def _work():
        t = db.execute(select(Ticker).where(Ticker.symbol == payload.symbol)).scalar_one_or_none()
        if not t:
            raise HTTPException(400, f"Unknown symbol '{payload.symbol}'. Create it first via POST /tickers/")
        row = MarketData(ticker_id=t.id, price=payload.price, ts=payload.ts)
        db.add(row)
        db.commit()
        db.refresh(row)
        return row
    return await anyio.to_thread.run_sync(_work)

# ---- Read market data by symbol ----
@app.get("/data/{symbol}", response_model=List[MarketDataOut])
async def get_by_symbol(
    symbol: str,
    frm: Optional[datetime] = Query(default=None, alias="from"),
    to: Optional[datetime] = None,
    db: Session = Depends(get_db),
):
    def _work():
        t = db.execute(select(Ticker).where(Ticker.symbol == symbol)).scalar_one_or_none()
        if not t:
            return []
        stmt = select(MarketData).where(MarketData.ticker_id == t.id)
        if frm:
            stmt = stmt.where(MarketData.ts >= frm)
        if to:
            stmt = stmt.where(MarketData.ts <= to)
        stmt = stmt.order_by(MarketData.ts.asc())
        return db.execute(stmt).scalars().all()
    return await anyio.to_thread.run_sync(_work)

# ---- Update/Delete by id (auth protected) ----
@app.put("/data/{id}", response_model=MarketDataOut, dependencies=[Depends(current_user)])
async def update_data(id: int, payload: MarketDataCreateBySymbol, db: Session = Depends(get_db)):
    def _work():
        row = db.get(MarketData, id)
        if not row:
            raise HTTPException(404, "Not found")
        t = db.execute(select(Ticker).where(Ticker.symbol == payload.symbol)).scalar_one_or_none()
        if not t:
            raise HTTPException(400, f"Unknown symbol '{payload.symbol}'. Create it first via POST /tickers/")
        row.ticker_id = t.id
        row.price = payload.price
        row.ts = payload.ts
        db.commit()
        db.refresh(row)
        return row
    return await anyio.to_thread.run_sync(_work)

@app.delete("/data/{id}", dependencies=[Depends(admin_required)])
async def delete_data(id: int, db: Session = Depends(get_db)):
    def _work():
        row = db.get(MarketData, id)
        if not row:
            raise HTTPException(404, "Not found")
        db.delete(row)
        db.commit()
        return {"status": "deleted", "id": id}
    return await anyio.to_thread.run_sync(_work)
