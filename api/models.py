import os
from sqlalchemy import Integer, String, Numeric, DateTime, ForeignKey, Index, UniqueConstraint
from sqlalchemy.orm import relationship, Mapped, mapped_column
from sqlalchemy.sql import func
from .db import Base

DB_SCHEMA = os.getenv("DB_SCHEMA", "market") or None

class Ticker(Base):
    __tablename__ = "ticker"
    __table_args__ = (
        UniqueConstraint("symbol", name="uq_ticker_symbol"),
        {"schema": DB_SCHEMA} if DB_SCHEMA else {},
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    symbol: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    name: Mapped[str | None] = mapped_column(String(100))
    sector: Mapped[str | None] = mapped_column(String(100))
    created_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    prices: Mapped[list["MarketData"]] = relationship(
        back_populates="ticker", cascade="all, delete-orphan"
    )

class MarketData(Base):
    __tablename__ = "market_data"
    __table_args__ = (
        Index("ix_market_data_ticker_ts", "ticker_id", "ts"),
        UniqueConstraint("ticker_id", "ts", name="uq_tickerid_ts"),
        {"schema": DB_SCHEMA} if DB_SCHEMA else {},
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ticker_id: Mapped[int] = mapped_column(
        ForeignKey(f'{DB_SCHEMA + "." if DB_SCHEMA else ""}ticker.id', ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    price: Mapped[Numeric] = mapped_column(Numeric(18, 6), nullable=False)
    ts: Mapped[DateTime] = mapped_column(DateTime(timezone=True), nullable=False, index=True, server_default=func.now())

    ticker: Mapped["Ticker"] = relationship(back_populates="prices")
