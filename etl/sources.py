from decimal import Decimal
from datetime import datetime, timezone
from tenacity import retry, wait_exponential, stop_after_attempt
import yfinance as yf
import pandas as pd

pd.options.mode.copy_on_write = True

def decimalize(x: float) -> Decimal:
    return Decimal(str(round(float(x), 6)))

@retry(wait=wait_exponential(multiplier=1, min=1, max=10), stop=stop_after_attempt(4))
def fetch_price_yahoo_snapshot(ticker: str) -> tuple[Decimal, datetime]:
    t = yf.Ticker(ticker)
    price = None
    try:
        fi = t.fast_info
        if fi and "lastPrice" in fi and fi["lastPrice"]:
            price = decimalize(fi["lastPrice"])
    except Exception:
        price = None

    if price is not None:
        return price, datetime.now(timezone.utc).replace(microsecond=0)

    df = t.history(period="1d", interval="1m")
    if df is None or df.empty:
        raise RuntimeError(f"No data from Yahoo for {ticker}")
    close_px = df["Close"].iloc[-1]
    ts_utc = df.index[-1].tz_convert("UTC").to_pydatetime().replace(microsecond=0)
    return decimalize(close_px), ts_utc
