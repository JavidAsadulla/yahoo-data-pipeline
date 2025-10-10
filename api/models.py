import os
from sqlalchemy import (
    BigInteger, Column, DateTime, DECIMAL, ForeignKey, Integer, String,
    UniqueConstraint, MetaData, text
)
from sqlalchemy.orm import declarative_base, relationship

DB_SCHEMA = os.getenv("DB_SCHEMA", "market")

metadata = MetaData(schema=DB_SCHEMA)
Base = declarative_base(metadata=metadata)

class Ticker(Base):
    __tablename__ = "ticker"

    id = Column(Integer, primary_key=True, autoincrement=True)
    symbol = Column(String(16), nullable=False, unique=True, index=True)
    name = Column(String(64))
    sector = Column(String(64))

    prices = relationship("Market", back_populates="ticker", cascade="all, delete-orphan")

class Market(Base):
    __tablename__ = "market"
    __table_args__ = (
        UniqueConstraint("ticker_id", "ts", name="uq_market_ticker_ts"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    ticker_id = Column(Integer, ForeignKey("ticker.id", ondelete="CASCADE"), index=True)
    price = Column(DECIMAL(18, 6), nullable=False)
    ts = Column(DateTime(timezone=True), nullable=False, server_default=text("CURRENT_TIMESTAMP"))

    ticker = relationship("Ticker", back_populates="prices")
