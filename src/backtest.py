"""Monthly-rebalanced cross-sectional momentum backtest on NSE stocks.

Timing (no look-ahead):
  * signal computed at close of last trading day of month t (S)
  * trades executed at close of the NEXT trading day (S+1)
  * holdings earn returns from S+1 close until the next trade date
Costs: `cost_bps` one-way, charged on turnover sum|w_new - w_drifted|.
"""
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"


@dataclass(frozen=True)
class Config:
    n_hold: int = 25                 # number of stocks held
    signal: str = "mom"              # "mom" (12-1 return) or "volmom" (12-1 / vol)
    trend_filter: bool = False       # hold cash when Nifty 500 < 200-day average
    cost_bps: float = 20.0           # one-way cost in basis points (0.20%)
    min_value_cr: float = 5.0        # min median daily traded value, INR crore
    lookback: int = 252
    skip: int = 21
    universe: str = "momentum"       # "momentum" or "all" (equal-weight all eligible)
    top_liquid: int | None = None    # point-in-time cap: only the N most-traded stocks at date
    delist_ret: float = 0.0          # return booked the day after a held stock stops trading for good


def load_data(source: str = "yf"):
    """source='yf': today's Nifty 500 via yfinance (survivorship-biased).
    source='pit': all NSE stocks from bhavcopies (point-in-time, bias-free)."""
    d = PROC if source == "yf" else ROOT / "data" / "processed_pit"
    px = pd.read_parquet(d / "adj_close.parquet")
    tv = pd.read_parquet(d / "traded_value.parquet").reindex(px.index)
    if source == "pit":
        # bhavcopy CLOSE/PREVCLOSE returns; pct_change of the price index would lose the
        # return on the day a stock resumes after a halt longer than the ffill limit.
        r = pd.read_parquet(d / "returns.parquet").reindex(index=px.index, columns=px.columns)
    else:
        r = px.pct_change(fill_method=None)
    if source == "yf":
        r = r.mask((r > 2.0) | (r < -0.8))  # mask obvious bad ticks (2 cases)
    bench = pd.read_parquet(PROC / "bench_NIFTY500.parquet")["NIFTY500"].reindex(px.index).ffill()
    return px, tv, r, bench


def rebalance_dates(idx):
    s = pd.Series(idx, index=idx)
    return s.groupby([idx.year, idx.month]).last().values


def signal_scores(px, r, d, cfg):
    i = px.index.get_loc(d)
    if i < cfg.lookback:
        return None
    p_now = px.iloc[i - cfg.skip]
    p_then = px.iloc[i - cfg.lookback]
    mom = p_now / p_then - 1
    if cfg.signal == "volmom":
        vol = r.iloc[i - cfg.lookback:i].std() * np.sqrt(252)
        mom = mom / vol
    return mom


def eligible(px, tv, d, cfg):
    i = px.index.get_loc(d)
    hist = px.iloc[max(0, i - cfg.lookback):i + 1]
    full_history = hist.notna().all() & (i >= cfg.lookback)
    med_val = tv.iloc[max(0, i - 63):i + 1].median() / 1e7  # crore
    ok = full_history & (med_val >= cfg.min_value_cr) & px.iloc[i].notna()
    if cfg.top_liquid:
        liq = tv.iloc[max(0, i - 126):i + 1].median()
        ok &= liq.rank(ascending=False) <= cfg.top_liquid
    return ok


def run(cfg: Config, data=None, start="2010-01-01", end=None):
    px, tv, r, bench = data if data is not None else load_data()
    idx = px.index
    ma200 = bench.rolling(200).mean()
    rdates = [d for d in rebalance_dates(idx) if d >= pd.Timestamp(start) - pd.offsets.MonthEnd(1)]
    if end:
        rdates = [d for d in rdates if d <= pd.Timestamp(end)]
    rdates = [d for d in rdates if idx.get_loc(d) >= cfg.lookback]

    daily = pd.Series(0.0, index=idx)
    turnover_log, holdings_log = [], {}
    w_prev = pd.Series(dtype=float)
    # Stocks that stop trading for good (>30 days before the data ends): delisted, merged or
    # suspended. Base case keeps the last traded price (delist_ret=0); a negative value is a
    # stress test, since the exit price of a failed company can be below its last trade.
    traded = r.notna()
    last_trade = traded[::-1].idxmax().where(traded.any())
    dead = last_trade[last_trade < idx[-1] - pd.Timedelta(days=30)]

    for k, s in enumerate(rdates):
        pos = idx.get_loc(s)
        if pos + 1 >= len(idx):
            break
        t0 = idx[pos + 1]                                        # trade date
        t1 = idx[idx.get_loc(rdates[k + 1]) + 1] if k + 1 < len(rdates) and idx.get_loc(rdates[k + 1]) + 1 < len(idx) else idx[-1]

        elig = eligible(px, tv, s, cfg)
        names = elig[elig].index
        if cfg.trend_filter and bench.loc[s] < ma200.loc[s]:
            w_new = pd.Series(dtype=float)                        # all cash
        elif len(names) == 0:
            w_new = pd.Series(dtype=float)
        elif cfg.universe == "all":
            w_new = pd.Series(1.0 / len(names), index=names)
        else:
            sc = signal_scores(px, r, s, cfg)
            sc = sc[names].dropna()
            top = sc.nlargest(cfg.n_hold).index
            w_new = pd.Series(1.0 / len(top), index=top) if len(top) else pd.Series(dtype=float)

        # turnover vs drifted previous weights
        allnames = w_new.index.union(w_prev.index)
        to = (w_new.reindex(allnames, fill_value=0) - w_prev.reindex(allnames, fill_value=0)).abs().sum()
        turnover_log.append((t0, to))
        holdings_log[t0] = list(w_new.index)

        # daily buy-and-hold returns over (t0, t1]
        seg = r.loc[t0:t1].iloc[1:]
        if cfg.delist_ret and len(w_new):
            seg = seg.copy()
            for n in w_new.index.intersection(dead.index):
                after = seg.index[seg.index > dead[n]]
                if dead[n] >= t0 and len(after):
                    seg.loc[after[0], n] = cfg.delist_ret
        if len(w_new):
            g = (1 + seg[w_new.index].fillna(0)).cumprod()        # missing return -> 0 (documented)
            val = (g * w_new).sum(axis=1)
            seg_ret = val / val.shift(1).fillna(1.0) - 1
            daily.loc[seg_ret.index] = seg_ret.values
            w_end = g.iloc[-1] * w_new
            w_prev = w_end / w_end.sum() if len(g) else w_new
        else:
            w_prev = pd.Series(dtype=float)
        # transaction cost on trade date
        daily.loc[t0] -= to * cfg.cost_bps / 1e4

    first = turnover_log[0][0] if turnover_log else idx[0]
    daily = daily.loc[first:]
    if end:
        daily = daily.loc[:end]
    to = pd.Series(dict(turnover_log))
    return daily, to, holdings_log
