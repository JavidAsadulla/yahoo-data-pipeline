from pydantic import BaseModel, Field, field_validator
from datetime import datetime, timezone
from decimal import Decimal
import re

TICKER_RE = re.compile(r"^[A-Z]{1,5}$")

class TickerCreate(BaseModel):
    symbol: str = Field(min_length=1, max_length=10)
    name: str | None = None
    sector: str | None = None

    @field_validator("symbol")
    @classmethod
    def validate_symbol(cls, v: str) -> str:
        if not TICKER_RE.match(v):
            raise ValueError("symbol must be 1–5 uppercase letters (A–Z)")
        return v

class TickerOut(BaseModel):
    id: int
    symbol: str
    name: str | None = None
    sector: str | None = None

    class Config:
        from_attributes = True

class MarketDataCreateBySymbol(BaseModel):
    symbol: str
    price: Decimal
    ts: datetime

    @field_validator("symbol")
    @classmethod
    def validate_symbol(cls, v: str) -> str:
        if not TICKER_RE.match(v):
            raise ValueError("symbol must be 1–5 uppercase letters (A–Z)")
        return v

    @field_validator("price")
    @classmethod
    def validate_price(cls, v: Decimal) -> Decimal:
        if v <= 0:
            raise ValueError("price must be > 0")
        return v

    @field_validator("ts")
    @classmethod
    def validate_ts(cls, v: datetime) -> datetime:
        ts = v if v.tzinfo else v.replace(tzinfo=timezone.utc)
        if ts > datetime.now(timezone.utc):
            raise ValueError("timestamp cannot be in the future")
        return ts

class MarketDataOut(BaseModel):
    id: int
    ticker_id: int
    price: Decimal
    ts: datetime

    class Config:
        from_attributes = True
