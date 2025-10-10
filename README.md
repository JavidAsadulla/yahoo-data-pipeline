# Yahoo API Data Pipeline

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
curl -X POST "http://localhost:8011/token?username=tester&role=admin" -H "accept: application/json"
```

Use the `access_token` as:

```bash
curl -H "Authorization: Bearer <TOKEN>" http://localhost:8011/tickers/
```

### 🪟 PowerShell Example (Windows)

PowerShell uses `Invoke-WebRequest` instead of curl syntax:

```powershell
$headers = @{
  "Authorization" = "Bearer <TOKEN>"
  "Content-Type"  = "application/json"
}

$body = '{"symbol":"AAPL","price":"190.123456","ts":"2025-01-01T10:00:00Z"}'

Invoke-WebRequest -Uri "http://localhost:8011/data/" -Method POST -Headers $headers -Body $body
```

---

### 💡 Note on Duplicates

Each record in `market.market` is **unique per `(ticker_id, ts)`**.  
If you try to insert the same timestamp twice for the same symbol, you’ll get:

```json
{"detail": "Duplicate (ticker, ts)"}
```

To insert a new valid record, just change the timestamp (for example, add 5 minutes):

```powershell
$body = '{"symbol":"AAPL","price":"191.456789","ts":"2025-01-01T10:05:00Z"}'
Invoke-WebRequest -Uri "http://localhost:8011/data/" -Method POST -Headers $headers -Body $body
```

✅ This ensures no duplicate time-series rows are created for the same ticker.

---

### 📊 Example: Uniqueness in `market.market`

| id | ticker_id | symbol | price      | ts                        |
|----|------------|---------|-------------|----------------------------|
| 1  | 1          | AAPL    | 190.123456  | 2025-01-01T10:00:00Z      |
| 2  | 1          | AAPL    | 191.456789  | 2025-01-01T10:05:00Z ✅   |
| 3  | 2          | MSFT    | 320.987654  | 2025-01-01T10:00:00Z ✅   |

> 🔒 The `(ticker_id, ts)` pair must be unique.  
> - ✅ Different symbols can share the same timestamp.  
> - ✅ The same symbol can have multiple timestamps.  
> - ❌ The same symbol *cannot* have the same timestamp twice.

---

## 🔄 End-to-End Data Flow

```
                         ┌─────────────────────────┐
                         │     Yahoo Finance       │
                         │  (public market data)   │
                         └────────────┬────────────┘
                                      │
                                      │ 1) Async ETL fetches prices
                                      ▼
┌─────────────────────────┐    writes rows     ┌──────────────────────────────┐
│         ETL             │  ───────────────▶  │     PostgreSQL (market.*)    │
│  (python / asyncio)     │                    │  - market.ticker             │
│  env: TICKERS, POLL...  │  ◀───────────────  │  - market.market             │
└────────────┬────────────┘    SELECTs/joins   └──────────────┬───────────────┘
             │                                              ▲ │
             │                                              │ │
             │                                CRUD + JWT    │ │
             ▼                              + /metrics      │ │
   ┌─────────────────────────┐     read/write                │ │
   │        FastAPI          │  ───────────────────────────▶ │ │
   │  /health /tickers /data │                               │ │
   │  /token /metrics        │  ◀─────────────────────────── │ │
   └────────────┬────────────┘         JSON responses        │ │
                │                                             │
                │ /metrics (Prometheus exposition format)     │
                ▼                                             │
        ┌───────────────────┐   scrape /metrics    ┌────────────────────────┐
        │    Prometheus     │  ─────────────────▶  │        Grafana         │
        │ (scrape:9091→API) │                     │  Dashboards + Alerts    │
        └─────────┬─────────┘  ◀────────────────   │  (ports: 3030)         │
                  │            query data-source   └────────────────────────┘
                  │
                  ▼
          Time-series store
```

### 📌 Ports & Endpoints

| Component   | URL / Port        | Description                     |
|--------------|------------------|----------------------------------|
| **FastAPI**  | `http://localhost:8011` | `/docs`, `/health`, `/metrics`, `/token` |
| **Prometheus** | `http://localhost:9091` | Scrapes API metrics automatically |
| **Grafana**  | `http://localhost:3030` | Preconfigured dashboards (admin/admin) |

---

## Configuration

`.env` variables:

- `DATABASE_URL`, `DB_SCHEMA`
- `JWT_SECRET`, `JWT_ALG`
- `API_PORT`
- `TICKERS`, `POLL_SECONDS`, `FETCH_CONCURRENCY`

---

## Testing

```bash
docker compose up -d db api
pytest -q
```
