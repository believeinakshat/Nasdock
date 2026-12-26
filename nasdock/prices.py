"""Download real daily closing prices and keep a copy on this computer."""
from pathlib import Path

import pandas as pd

DATA = Path(__file__).parent.parent / "data"
PRICES_PATH = DATA / "prices.csv"
START = "2012-06-01"
LISTED = pd.read_csv(Path(__file__).parent / "stocks.csv", index_col="symbol", keep_default_na=False)
STOCKS = LISTED["name"].to_dict()
# The network learned from these eight only. Every other stock is new to it.
TRAINED = ["AAPL", "MSFT", "GOOGL", "AMZN", "NVDA", "META", "TSLA", "NFLX"]
ENOUGH = 0.9


def last_finished_day(now: pd.Timestamp | None = None) -> pd.Timestamp:
    """The latest date whose closing price is final: today from 16:30 New York time, otherwise yesterday."""
    now = now or pd.Timestamp.now(tz="America/New_York")
    today = now.normalize().tz_localize(None)
    return today if now.hour * 60 + now.minute >= 16 * 60 + 30 else today - pd.Timedelta(days=1)


def finished_days(prices: pd.DataFrame, now: pd.Timestamp | None = None) -> pd.DataFrame:
    """Drop today's row until the market has closed, because its price is still moving."""
    return prices[prices.index <= last_finished_day(now)]


def check(prices: pd.DataFrame) -> pd.DataFrame:
    """Keep stocks with a price on every day since they were listed. Stop if too many are missing."""
    days = prices.index
    if days.has_duplicates or not days.is_monotonic_increasing:
        raise ValueError("The downloaded prices have repeated or unsorted dates.")
    good = [stock for stock in STOCKS if stock in prices and (first := prices[stock].first_valid_index()) is not None
            and prices[stock].loc[first:].gt(0).all()]
    if len(good) < ENOUGH * len(STOCKS) or not set(TRAINED) <= set(good):
        raise ValueError(f"Prices came back complete for only {len(good)} of {len(STOCKS)} stocks. Try again in a few minutes.")
    return prices[good]


def download() -> pd.DataFrame:
    """Closing prices, adjusted for splits and dividends, from Yahoo Finance through yfinance."""
    import yfinance

    prices = yfinance.download(list(STOCKS), start=START, auto_adjust=True, progress=False, timeout=30)["Close"]
    prices.index = pd.DatetimeIndex(prices.index).tz_localize(None).normalize()
    prices.columns.name = None
    prices = prices.dropna(how="all").sort_index()
    prices = check(finished_days(prices))
    PRICES_PATH.parent.mkdir(exist_ok=True)
    prices.to_csv(PRICES_PATH, index_label="date")
    return prices


def load() -> pd.DataFrame:
    if not PRICES_PATH.exists():
        return download()
    return check(pd.read_csv(PRICES_PATH, index_col="date", parse_dates=True))


if __name__ == "__main__":
    saved = download()
    print(f"Saved {len(saved)} days for {saved.shape[1]} stocks, {saved.index[0].date()} to {saved.index[-1].date()}")
