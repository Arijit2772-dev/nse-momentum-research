import numpy as np
import pandas as pd

RF = 0.06  # annual risk-free rate assumption (approx. Indian T-bill / liquid fund)


def summary(daily: pd.Series, turnover: pd.Series | None = None) -> dict:
    daily = daily.dropna()
    # Calendar time, not trading-day count: NSE has ~248 sessions a year, so len/252
    # would undercount years and overstate CAGR.
    yrs = (daily.index[-1] - daily.index[0]).days / 365.25
    eq = (1 + daily).cumprod()
    cagr = eq.iloc[-1] ** (1 / yrs) - 1
    vol = daily.std() * np.sqrt(252)
    ex = daily - RF / 252
    sharpe = ex.mean() / daily.std() * np.sqrt(252)
    dd = eq / eq.cummax() - 1
    out = {"CAGR": cagr, "Vol": vol, "Sharpe": sharpe, "MaxDD": dd.min(),
           "Calmar": cagr / abs(dd.min())}
    if turnover is not None and len(turnover):
        out["Turnover/yr"] = turnover.sum() / yrs
    return out


def block_bootstrap_sharpe(daily: pd.Series, n=2000, block=21, seed=0):
    """Stationary-ish block bootstrap CI for annualised Sharpe."""
    x = (daily.dropna() - RF / 252).values
    raw = daily.dropna().values
    rng = np.random.default_rng(seed)
    T = len(x)
    nb = int(np.ceil(T / block))
    out = np.empty(n)
    for b in range(n):
        starts = rng.integers(0, T - block, nb)
        ids = (starts[:, None] + np.arange(block)).ravel()[:T]
        out[b] = x[ids].mean() / raw[ids].std() * np.sqrt(252)
    return np.percentile(out, [2.5, 97.5])


def drawdown(daily):
    eq = (1 + daily).cumprod()
    return eq / eq.cummax() - 1
