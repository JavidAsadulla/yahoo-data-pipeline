from datetime import datetime
from decimal import Decimal
from pydantic import BaseModel, Field, field_validator

SYMBOL_RE = r"^[A-Z]{1,10}$"

class TickerCreate(BaseModel):
    symbol: str = Field(..., pattern=SYMBOL_RE)
    name: str | None = None
    sector: str | None = None

class TickerOut(BaseModel):
    id: int
    symbol: str
    name: str | None = None
    sector: str | None = None

    class Config:
        from_attributes = True

class MarketCreate(BaseModel):
    symbol: str = Field(..., pattern=SYMBOL_RE)
    price: Decimal = Field(..., max_digits=18, decimal_places=6)
    ts: datetime

    @field_validator("ts")
    @classmethod
    def ensure_tz(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("ts must be timezone-aware (e.g., ISO8601 with Z)")
        return v

class MarketUpdate(BaseModel):
    price: Decimal | None = Field(None, max_digits=18, decimal_places=6)
    ts: datetime | None = None

class MarketOut(BaseModel):
    id: int
    ticker_id: int
    price: Decimal
    ts: datetime

    class Config:
        from_attributes = True
