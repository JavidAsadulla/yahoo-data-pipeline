from datetime import datetime
from typing import List, Optional

from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from prometheus_fastapi_instrumentator import Instrumentator
from prometheus_client import Counter
from sqlalchemy import select, and_, func
from sqlalchemy.exc import IntegrityError

from .logging_conf import setup_logging
from .db import ensure_schema, get_session
from .models import Base, Ticker, Market
from .schemas import TickerCreate, TickerOut, MarketCreate, MarketOut, MarketUpdate
from .auth import current_user, admin_required, create_token

logger = setup_logging()
app = FastAPI(title="Yahoo Market Data API", version="2.0.0")
MARKET_ROWS_CREATED = Counter("market_rows_created_total", "Market rows created", ["symbol"])


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"],
)

@app.on_event("startup")
def startup():
    logger.info("startup_begin")
    ensure_schema()
    with get_session() as s:
        Base.metadata.create_all(bind=s.bind)
    Instrumentator().instrument(app).expose(app)
    _seed_default_tickers()
    logger.info("startup_done")

def _seed_default_tickers():
    defaults = [
        ("AAPL", "Apple Inc.", "Technology"),
        ("MSFT", "Microsoft Corp.", "Technology"),
        ("TSLA", "Tesla Inc.", "Automotive"),
        ("AMZN", "Amazon.com, Inc.", "Retail"),
        ("GOOGL", "Alphabet Inc.", "Communication Services"),
        ("META", "Meta Platforms, Inc.", "Communication Services"),
        ("NVDA", "NVIDIA Corp.", "Semiconductors"),
        ("NFLX", "Netflix, Inc.", "Entertainment"),
        ("ORCL", "Oracle Corp.", "Technology"),
        ("IBM", "International Business Machines", "Technology"),
    ]
    with get_session() as s:
        count = s.execute(select(func.count(Ticker.id))).scalar_one()
        if count == 0:
            for sym, name, sec in defaults:
                s.add(Ticker(symbol=sym, name=name, sector=sec))

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/token")
def token(username: str, role: str = "user", ttl_seconds: int = 3600):
    if role not in {"user", "admin"}:
        raise HTTPException(status_code=400, detail="role must be 'user' or 'admin'")
    return {"access_token": create_token(username, role, ttl_seconds), "token_type": "bearer"}

@app.get("/tickers/", response_model=List[TickerOut])
def list_tickers():
    with get_session() as s:
        rows = s.execute(select(Ticker).order_by(Ticker.symbol)).scalars().all()
        return rows

@app.post("/tickers/", response_model=TickerOut)
def create_ticker(payload: TickerCreate, _=Depends(current_user)):
    with get_session() as s:
        t = Ticker(symbol=payload.symbol, name=payload.name, sector=payload.sector)
        s.add(t)
        try:
            s.flush()
        except IntegrityError:
            raise HTTPException(status_code=409, detail="Ticker already exists")
        s.refresh(t)
        return t

@app.post("/data/", response_model=MarketOut)
def create_market(payload: MarketCreate, _=Depends(current_user)):
    with get_session() as s:
        ticker = s.execute(select(Ticker).where(Ticker.symbol == payload.symbol)).scalar_one_or_none()
        if not ticker:
            raise HTTPException(status_code=404, detail="Ticker not found")
        m = Market(ticker_id=ticker.id, price=payload.price, ts=payload.ts)
        s.add(m)
        try:
            s.flush()
        except IntegrityError:
            raise HTTPException(status_code=409, detail="Duplicate (ticker, ts)")
        s.refresh(m)
        try:
            MARKET_ROWS_CREATED.labels(symbol=payload.symbol).inc()
        except Exception:
            pass
        return m

@app.get("/data/{symbol}", response_model=List[MarketOut])
def list_market(
    symbol: str,
    date_from: Optional[datetime] = Query(default=None),
    date_to: Optional[datetime] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
):
    with get_session() as s:
        ticker = s.execute(select(Ticker).where(Ticker.symbol == symbol)).scalar_one_or_none()
        if not ticker:
            raise HTTPException(status_code=404, detail="Ticker not found")
        conds = [Market.ticker_id == ticker.id]
        if date_from is not None:
            conds.append(Market.ts >= date_from)
        if date_to is not None:
            conds.append(Market.ts <= date_to)
        q = (
            select(Market)
            .where(and_(*conds))
            .order_by(Market.ts.asc())
            .limit(limit)
            .offset(offset)
        )
        return s.execute(q).scalars().all()

@app.put("/data/{market_id}", response_model=MarketOut)
def update_market(market_id: int, payload: MarketUpdate, _=Depends(current_user)):
    with get_session() as s:
        m = s.get(Market, market_id)
        if not m:
            raise HTTPException(status_code=404, detail="Market row not found")
        if payload.price is not None:
            m.price = payload.price
        if payload.ts is not None:
            m.ts = payload.ts
        try:
            s.flush()
        except IntegrityError:
            raise HTTPException(status_code=409, detail="Conflicts with existing (ticker, ts)")
        s.refresh(m)
        try:
            MARKET_ROWS_CREATED.labels(symbol=payload.symbol).inc()
        except Exception:
            pass
        return m

@app.delete("/data/{market_id}")
def delete_market(market_id: int, _=Depends(admin_required)):
    with get_session() as s:
        m = s.get(Market, market_id)
        if not m:
            raise HTTPException(status_code=404, detail="Market row not found")
        s.delete(m)
        return {"deleted": market_id}
