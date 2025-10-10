import time
import random
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional
import requests
import yfinance as yf
from tenacity import retry, stop_after_attempt, wait_exponential


_SESSION = requests.Session()
_SESSION.headers.update({
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/127.0 Safari/537.36"
    ),
    "Accept": "application/json,text/plain,*/*",
    "Accept-Language": "en-US,en;q=0.9",
    "Connection": "keep-alive",
})


try:
    import yfinance.shared as yfs
    yfs._SESSION = _SESSION
except Exception:
    pass

def _decimalize(x) -> Optional[Decimal]:
    if x is None:
        return None
    d = Decimal(str(x))
    d = d.quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)
    return d.normalize()


def _respectful_delay():
    """Small jitter delay to spread out Yahoo requests."""
    time.sleep(random.uniform(0.5, 1.2))


@retry(stop=stop_after_attempt(4), wait=wait_exponential(multiplier=0.5, max=6))
def fetch_latest_price(symbol: str) -> tuple[Optional[Decimal], Optional[datetime]]:
    """
    Fetch latest price for symbol using yfinance.
    Handles rate limits and Yahoo 429 responses gracefully.
    """
    _respectful_delay()
    tkr = yf.Ticker(symbol)

    try:
        price = getattr(tkr.fast_info, "last_price", None)
        if price is not None:
            return _decimalize(price), datetime.now(timezone.utc)
    except Exception:
        pass


    for interval in ("1m", "2m", "5m"):
        _respectful_delay()
        try:
            hist = tkr.history(period="1d", interval=interval, prepost=True, raise_errors=False)
            if hist is not None and not hist.empty:
                row = hist.iloc[-1]
                price = _decimalize(row.get("Close"))
                ts = row.name.to_pydatetime().astimezone(timezone.utc)
                if price:
                    return price, ts
        except Exception:
            continue


    url = f"https://query2.finance.yahoo.com/v8/finance/chart/{symbol}?interval=1d&range=1d"
    for attempt in range(3):
        _respectful_delay()
        try:
            r = _SESSION.get(url, timeout=10)
            if r.status_code in (429, 999):
                sleep_s = 2 * (attempt + 1)
                print(f"[{symbol}] Rate limited ({r.status_code}), retrying in {sleep_s}s...")
                time.sleep(sleep_s)
                continue
            r.raise_for_status()
            data = r.json()
            meta = data.get("chart", {}).get("result", [{}])[0].get("meta", {})
            price = meta.get("regularMarketPrice")
            if price:
                return _decimalize(price), datetime.now(timezone.utc)
        except Exception:
            continue

    return None, None
