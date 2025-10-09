import os
from datetime import datetime, timezone
from sqlalchemy import (
    BigInteger, Column, DateTime, DECIMAL, ForeignKey, Integer, String,
    UniqueConstraint, text
)
from sqlalchemy.orm import declarative_base, relationship

DB_SCHEMA = os.getenv("DB_SCHEMA", "market")
Base = declarative_base()

def tz_aware_now():
    return datetime.now(timezone.utc)

class Ticker(Base):
    __tablename__ = "ticker"
    __table_args__ = {"schema": DB_SCHEMA}

    id = Column(Integer, primary_key=True, autoincrement=True)
    symbol = Column(String(16), nullable=False, unique=True, index=True)
    name = Column(String(64))
    sector = Column(String(64))

    prices = relationship("Market", back_populates="ticker", cascade="all, delete-orphan")

class Market(Base):
    __tablename__ = "market"
    __table_args__ = (
        UniqueConstraint("ticker_id", "ts", name="uq_market_ticker_ts"),
        {"schema": DB_SCHEMA},
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    ticker_id = Column(Integer, ForeignKey(f'"{DB_SCHEMA}".ticker.id', ondelete="CASCADE"), index=True)
    price = Column(DECIMAL(18, 6), nullable=False)
    ts = Column(DateTime(timezone=True), nullable=False, server_default=text("NOW() AT TIME ZONE 'UTC'"))

    ticker = relationship("Ticker", back_populates="prices")
