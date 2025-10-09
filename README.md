# Yahoo Data Pipeline v2

A complete mini data platform that ingests **Yahoo Finance** prices for 10 tickers, stores them in **PostgreSQL**, and exposes a **FastAPI** CRUD API with **JWT auth**, **pagination**, and **metrics**. Includes **Prometheus** and **Grafana** dashboards.

## Architecture

```
Yahoo Finance → ETL (async) → PostgreSQL (market.ticker, market.market)
                                  │
                                  ▼
                           FastAPI CRUD + /token + /metrics
                                  │
                 Prometheus ──────┘
                      │
                  Grafana
```

### Entities

- **market.ticker**: `id (serial PK)`, `symbol` (unique), `name`, `sector`
- **market.market**: `id (bigserial PK)`, `ticker_id` (FK → ticker.id, cascade), `price (DECIMAL 18,6)`, `ts (timestamptz)`, `UNIQUE (ticker_id, ts)`

## Quick Start

```bash
cp .env.example .env
docker compose up --build
```

- API docs: http://localhost:8011/docs
- Prometheus: http://localhost:9091
- Grafana: http://localhost:3030 (admin/admin)

## Default 10 Tickers (auto-seeded)

AAPL, MSFT, TSLA, AMZN, GOOGL, META, NVDA, NFLX, ORCL, IBM

## API Overview

- `GET /health` → `{ "status": "ok" }`
- `POST /token` → demo JWT generator: query params `username`, `role=[user|admin]`, `ttl_seconds`
- `GET /tickers/`
- `POST /tickers/` *(auth required)*
- `POST /data/` *(auth required)* — create market row by `symbol`
- `GET /data/{symbol}` — filters: `date_from`, `date_to`, `limit`, `offset`
- `PUT /data/{market_id}` *(auth required)*
- `DELETE /data/{market_id}` *(admin required)*

### Example (generate token)

```bash
curl -X POST "http://localhost:8000/token?username=tester&role=admin" -H "accept: application/json"
```

Use the `access_token` as:

```bash
curl -H "Authorization: Bearer <TOKEN>" http://localhost:8000/tickers/
```

### Create a market row

```bash
curl -X POST http://localhost:8000/data/ \
  -H "Authorization: Bearer <TOKEN)" -H "Content-Type: application/json" \
  -d '{"symbol":"AAPL","price":"190.123456","ts":"2025-01-01T10:00:00Z"}'
```

### Read data with pagination & filters

```bash
curl "http://localhost:8000/data/AAPL?limit=50&offset=0&date_from=2025-01-01T00:00:00Z"
```

## Design Decisions & Trade-offs

- **Decimal(18,6)** avoids float rounding issues for money.
- **UNIQUE (ticker_id, ts)** enforces idempotency in ingestion.
- **JWT demo** keeps auth simple; production would add users/roles storage.
- **Async ETL** + concurrency controls improve latency and throughput without external schedulers.

## Testing

```bash
docker compose up -d db api
pytest -q
```

## Configuration

`.env` variables:

- `DATABASE_URL`, `DB_SCHEMA`
- `JWT_SECRET`, `JWT_ALG`
- `API_PORT`
- `TICKERS`, `POLL_SECONDS`, `FETCH_CONCURRENCY`

## Next Steps (nice-to-have)

- Alembic migrations
- Rate limit/backoff aware of Yahoo API terms
- Bulk upsert for faster historical loads
