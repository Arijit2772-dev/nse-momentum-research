"""Download daily OHLCV for current Nifty 500 constituents + benchmarks via yfinance.

Note: using *today's* constituents introduces survivorship bias (stocks that were
dropped or delisted since 2010 are missing). This is documented in the README.
"""
import time
from pathlib import Path

import pandas as pd
import yfinance as yf

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
RAW.mkdir(parents=True, exist_ok=True)

START = "2009-01-01"  # one extra year so 12-month momentum is available from 2010
BENCHMARKS = {"^NSEI": "NIFTY50", "^CRSLDX": "NIFTY500"}


def fetch(tickers, name):
    out = RAW / f"{name}.parquet"
    if out.exists():
        print(f"skip {name} (cached)")
        return
    for attempt in range(3):
        try:
            df = yf.download(tickers, start=START, auto_adjust=False, actions=False,
                             progress=False, threads=True, group_by="column")
            if df is not None and not df.empty:
                df.to_parquet(out)
                print(f"saved {name}: {df.shape}")
                return
        except Exception as e:  # noqa: BLE001
            print(f"{name} attempt {attempt+1} failed: {e}")
        time.sleep(5 * (attempt + 1))
    print(f"FAILED {name}")


def main():
    uni = pd.read_csv(ROOT / "data" / "universe" / "nifty500.csv")
    syms = [f"{s.strip()}.NS" for s in uni["Symbol"]]
    batch = 50
    for i in range(0, len(syms), batch):
        fetch(syms[i:i + batch], f"stocks_{i // batch:02d}")
        time.sleep(2)
    for t, n in BENCHMARKS.items():
        fetch(t, f"bench_{n}")


if __name__ == "__main__":
    main()
