import os
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, DeclarativeBase

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql+psycopg://admin:pgpass@db:5432/yahoo")
DB_SCHEMA = os.getenv("DB_SCHEMA", "market")

engine = create_engine(DATABASE_URL, pool_pre_ping=True, future=True)

class Base(DeclarativeBase):
    pass

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)

def ensure_schema():
    if engine.url.get_backend_name().startswith("postgres") and DB_SCHEMA:
        with engine.begin() as conn:
            conn.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{DB_SCHEMA}"'))

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
