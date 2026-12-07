"""Synthetic-data tests for the backtest engine: timing, costs, delistings."""
import numpy as np
import pandas as pd
import pytest

from backtest import Config, run


def make_data(n_stocks=30, start="2015-01-01", end="2017-12-31", seed=1):
    idx = pd.bdate_range(start, end)
    rng = np.random.default_rng(seed)
    r = pd.DataFrame(rng.normal(0.0005, 0.02, (len(idx), n_stocks)), index=idx,
                     columns=[f"S{i}" for i in range(n_stocks)])
    r.iloc[0] = np.nan
    px = (1 + r.fillna(0)).cumprod()
    tv = pd.DataFrame(1e9, index=idx, columns=r.columns)        # Rs 100 crore a day: all liquid
    bench = px.mean(axis=1)
    return px, tv, r, bench


def test_no_look_ahead():
    """Changing prices after date D must not change any strategy return up to D."""
    px, tv, r, bench = make_data()
    cfg = Config(n_hold=5, cost_bps=20)
    base, _, _ = run(cfg, (px, tv, r, bench), start="2016-01-01")
    D = pd.Timestamp("2016-09-15")
    r2 = r.copy()
    r2.loc[r2.index > D] = np.random.default_rng(7).normal(0, 0.05, r2.loc[r2.index > D].shape)
    px2 = (1 + r2.fillna(0)).cumprod()
    alt, _, _ = run(cfg, (px2, tv, r2, px2.mean(axis=1)), start="2016-01-01")
    pd.testing.assert_series_equal(base.loc[:D], alt.loc[:D])
    assert not base.loc[D:].iloc[1:].equals(alt.loc[D:].iloc[1:])


def test_trades_at_next_close():
    """A stock that jumps on the trade date itself (S+1) must not contribute that jump."""
    px, tv, r, bench = make_data()
    cfg = Config(n_hold=30, cost_bps=0)                         # hold everything
    base, to, hold = run(cfg, (px, tv, r, bench), start="2016-01-01")
    t0 = sorted(hold)[3]                                        # a trade date
    r2 = r.copy()
    r2.loc[t0] += 0.5                                           # +50% for every stock on t0
    alt, _, _ = run(cfg, (px, tv, r2, bench), start="2016-01-01")
    # the portfolio held from the previous trade earns t0's return; the new one starts after t0
    assert alt.loc[t0] == pytest.approx(base.loc[t0] + 0.5, abs=1e-9)


def test_costs_charged_on_turnover():
    px, tv, r, bench = make_data()
    zero = r.copy()
    zero.iloc[1:] = 0.0
    pxz = (1 + zero.fillna(0)).cumprod()
    # signal needs dispersion: use the original prices for ranking but zero returns for P&L
    cfg = Config(n_hold=5, cost_bps=50)
    d, to, _ = run(cfg, (px, tv, zero, bench), start="2016-01-01")
    for t, x in to.items():
        assert d.loc[t] == pytest.approx(-x * 50 / 1e4, abs=1e-12)
    assert to.iloc[0] == pytest.approx(1.0)                     # first trade: cash -> fully invested


def test_trend_filter_goes_to_cash():
    px, tv, r, bench = make_data()
    falling = pd.Series(np.linspace(200, 100, len(bench)), index=bench.index)
    d, to, hold = run(Config(n_hold=5, trend_filter=True), (px, tv, r, falling), start="2016-01-01")
    assert (d == 0).all() and all(len(v) == 0 for v in hold.values())


def test_delisting_return_applied_once():
    px, tv, r, bench = make_data()
    cfg = Config(n_hold=30, cost_bps=0)                         # holds every stock
    _, _, hold = run(cfg, (px, tv, r, bench), start="2016-01-01")
    t0 = sorted(hold)[5]
    stop = r.index[r.index.get_loc(t0) + 5]
    r2, px2 = r.copy(), px.copy()
    r2.loc[r2.index > stop, "S0"] = np.nan                      # S0 stops trading for good
    px2.loc[px2.index > stop, "S0"] = np.nan
    a, _, _ = run(Config(n_hold=30, cost_bps=0, delist_ret=0.0), (px2, tv, r2, bench), start="2016-01-01")
    b, _, _ = run(Config(n_hold=30, cost_bps=0, delist_ret=-1.0), (px2, tv, r2, bench), start="2016-01-01")
    day = r.index[r.index.get_loc(stop) + 1]
    diff = (a - b).abs()
    assert diff.loc[day] > 0.02                                 # ~1/30 of the book wiped out
    assert diff.loc[:stop].max() == 0
