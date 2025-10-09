from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional
import yfinance as yf
from tenacity import retry, stop_after_attempt, wait_exponential

def _decimalize(x) -> Optional[Decimal]:
    if x is None:
        return None
    return Decimal(str(round(float(x), 6)))

@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=0.5, max=4))
def fetch_latest_price(symbol: str) -> tuple[Optional[Decimal], Optional[datetime]]:
    tkr = yf.Ticker(symbol)
    try:
        p = tkr.fast_info.last_price
        if p is not None:
            return _decimalize(p), datetime.now(timezone.utc)
    except Exception:
        pass
    hist = tkr.history(period="1d", interval="1m")
    if hist is None or hist.empty:
        return None, None
    last_row = hist.iloc[-1]
    price = _decimalize(last_row.get("Close"))
    ts = last_row.name.to_pydatetime().astimezone(timezone.utc)
    return price, ts
