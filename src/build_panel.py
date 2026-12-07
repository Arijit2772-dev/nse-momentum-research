"""Combine raw yfinance batches into clean wide panels (dates x symbols)."""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW, OUT = ROOT / "data" / "raw", ROOT / "data" / "processed"
OUT.mkdir(parents=True, exist_ok=True)


def load(field):
    frames = [pd.read_parquet(p)[field] for p in sorted(RAW.glob("stocks_*.parquet"))]
    df = pd.concat(frames, axis=1)
    df.columns = [c.replace(".NS", "") for c in df.columns]
    return df.sort_index()


def main():
    # Split/bonus-adjusted *price* (Yahoo "Close" with auto_adjust=False), not "Adj Close":
    # Adj Close also reinvests dividends, while NSE bhavcopy returns (the bias-free panel)
    # are price-only. Using Close keeps the biased-vs-point-in-time comparison like-for-like.
    adj = load("Close")
    close = load("Close")
    vol = load("Volume")
    adj = adj.dropna(axis=1, how="all")
    close, vol = close[adj.columns], vol[adj.columns]

    # Drop sparse rows (e.g. Saturday special sessions where only a handful of
    # tickers have a print). Returns over those days roll into the next session.
    avail = adj.notna().sum(axis=1)
    sparse = avail < 0.5 * avail.rolling(21, center=True, min_periods=1).median()
    print("dropping sparse dates:", [d.date() for d in adj.index[sparse]])
    adj, close, vol = adj[~sparse], close[~sparse], vol[~sparse]

    # Data-quality flag: daily moves > +200% / < -80% are almost always bad ticks
    r = adj.pct_change(fill_method=None)
    bad = (r > 2.0) | (r < -0.8)
    print("suspicious daily moves:", int(bad.sum().sum()))
    print(r[bad].stack().sort_values().head(10))

    traded_value = close * vol  # INR traded per day
    adj.to_parquet(OUT / "adj_close.parquet")
    traded_value.to_parquet(OUT / "traded_value.parquet")

    for n in ["NIFTY50", "NIFTY500"]:
        b = pd.read_parquet(RAW / f"bench_{n}.parquet")
        s = b["Close"].squeeze()
        s.name = n
        s.to_frame().to_parquet(OUT / f"bench_{n}.parquet")

    cov = adj.notna().groupby(adj.index.year).last().sum(axis=1)
    print("stocks with data at each year-end:\n", cov.to_string())
    print("panel:", adj.shape, adj.index.min().date(), "->", adj.index.max().date())


if __name__ == "__main__":
    main()
