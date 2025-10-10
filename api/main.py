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

# -----------------------------------------------------------------------------
# App & Logging
# -----------------------------------------------------------------------------
logger = setup_logging()
app = FastAPI(title="Yahoo Market Data API", version="2.0.0")

# Prometheus metrics (MUST be declared before startup)
Instrumentator().instrument(app).expose(app)

MARKET_ROWS_CREATED = Counter(
    "market_rows_created_total",
    "Total number of market rows created",
    ["symbol"],
)

# CORS middleware (allowing all origins)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# -----------------------------------------------------------------------------
# Startup Logic
# -----------------------------------------------------------------------------
@app.on_event("startup")
def startup():
    """Initialize DB schema and seed default tickers."""
    logger.info("startup_begin")
    ensure_schema()
    with get_session() as s:
        Base.metadata.create_all(bind=s.bind)
    _seed_default_tickers()
    logger.info("startup_done")

# -----------------------------------------------------------------------------
# Helpers
# -----------------------------------------------------------------------------
def _seed_default_tickers():
    """Populate the ticker table with default companies if empty."""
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
            logger.info("Seeding 10 default tickers...")
            for sym, name, sec in defaults:
                s.add(Ticker(symbol=sym, name=name, sector=sec))
            s.commit()
            logger.info("Ticker seeding completed")
        else:
            logger.info(f"Ticker table already has {count} rows, skipping seed.")

# -----------------------------------------------------------------------------
# Health & Auth
# -----------------------------------------------------------------------------
@app.get("/health")
def health():
    """Basic health check."""
    return {"status": "ok"}

@app.post("/token")
def token(username: str, role: str = "user", ttl_seconds: int = 3600):
    """Generate a JWT token (user or admin)."""
    if role not in {"user", "admin"}:
        raise HTTPException(status_code=400, detail="role must be 'user' or 'admin'")
    return {
        "access_token": create_token(username, role, ttl_seconds),
        "token_type": "bearer",
    }

# -----------------------------------------------------------------------------
# Admin Utilities
# -----------------------------------------------------------------------------
@app.post("/admin/seed", dependencies=[Depends(admin_required)])
def reseed_tickers():
    """Manually reseed tickers (admin only)."""
    _seed_default_tickers()
    return {"status": "ok", "message": "Tickers reseeded"}

# -----------------------------------------------------------------------------
# Ticker Endpoints
# -----------------------------------------------------------------------------
@app.get("/tickers/", response_model=List[TickerOut])
def list_tickers():
    with get_session() as s:
        rows = s.execute(select(Ticker).order_by(Ticker.symbol)).scalars().all()
        return [TickerOut.from_orm(r) for r in rows]

@app.post("/tickers/", response_model=TickerOut)
def create_ticker(payload: TickerCreate, _=Depends(current_user)):
    """Add a new ticker."""
    with get_session() as s:
        t = Ticker(symbol=payload.symbol, name=payload.name, sector=payload.sector)
        s.add(t)
        try:
            s.flush()
            s.refresh(t)
            s.commit()
        except IntegrityError:
            s.rollback()
            raise HTTPException(status_code=409, detail="Ticker already exists")
        return t

# -----------------------------------------------------------------------------
# Market Data Endpoints
# -----------------------------------------------------------------------------
@app.post("/data/", response_model=MarketOut)
def create_market(payload: MarketCreate, _=Depends(current_user)):
    """Insert a new market price record."""
    with get_session() as s:
        ticker = s.execute(select(Ticker).where(Ticker.symbol == payload.symbol)).scalar_one_or_none()
        if not ticker:
            raise HTTPException(status_code=404, detail="Ticker not found")

        m = Market(ticker_id=ticker.id, price=payload.price, ts=payload.ts)
        s.add(m)
        try:
            s.flush()
            s.refresh(m)
            s.commit()
            MARKET_ROWS_CREATED.labels(symbol=payload.symbol).inc()
        except IntegrityError:
            s.rollback()
            raise HTTPException(status_code=409, detail="Duplicate (ticker, ts)")

        return m

@app.get("/data/{symbol}", response_model=List[MarketOut])
def list_market(
    symbol: str,
    date_from: Optional[datetime] = Query(None),
    date_to: Optional[datetime] = Query(None),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
):
    """Retrieve market data for a given symbol."""
    with get_session() as s:
        ticker = s.execute(select(Ticker).where(Ticker.symbol == symbol)).scalar_one_or_none()
        if not ticker:
            raise HTTPException(status_code=404, detail="Ticker not found")

        conds = [Market.ticker_id == ticker.id]
        if date_from:
            conds.append(Market.ts >= date_from)
        if date_to:
            conds.append(Market.ts <= date_to)

        q = (
            select(Market)
            .where(and_(*conds))
            .order_by(Market.ts.asc())
            .limit(limit)
            .offset(offset)
        )
        rows = s.execute(q).scalars().all()
        return [MarketOut.from_orm(m) for m in rows]

@app.put("/data/{market_id}", response_model=MarketOut)
def update_market(market_id: int, payload: MarketUpdate, _=Depends(current_user)):
    """Update a market row by ID."""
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
            s.refresh(m)
            s.commit()
            MARKET_ROWS_CREATED.labels(symbol=payload.symbol).inc()
        except IntegrityError:
            s.rollback()
            raise HTTPException(status_code=409, detail="Conflicts with existing (ticker, ts)")

        return m

@app.delete("/data/{market_id}")
def delete_market(market_id: int, _=Depends(admin_required)):
    """Delete a market row (admin only)."""
    with get_session() as s:
        m = s.get(Market, market_id)
        if not m:
            raise HTTPException(status_code=404, detail="Market row not found")
        s.delete(m)
        s.commit()
        return {"deleted": market_id}
