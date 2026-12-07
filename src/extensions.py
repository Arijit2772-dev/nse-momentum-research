"""Practitioner checks on the selected point-in-time strategy.

1. Delisting stress: book -30% / -50% / -100% the day after a held stock stops trading for good.
2. Capacity: how much money the strategy can run before market impact eats the edge.
   Square-root impact model (cost = k * daily_vol * sqrt(trade / ADV)), k = 0.5 and 1, on top of 20 bps,
   trades sized from the actual rebalance weights, ADV = 63-day median traded value.
3. A real, investable momentum product: UTI Nifty 200 Momentum 30 Index Fund (direct, growth)
   NAVs from mfapi.in, compared month by month over the period it exists.

Writes results/pit/{delisting_sensitivity,capacity,vs_momentum_index_fund}.csv
"""
import json
import sys
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from backtest import Config, load_data, run  # noqa: E402
from metrics import summary  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results" / "pit"
RAW = ROOT / "data" / "raw"
RAW.mkdir(parents=True, exist_ok=True)
OOS_START = "2020-01-01"

data = load_data("pit")
px, tv, r, bench = data
g = pd.read_csv(RES / "grid_is_oos.csv").sort_values("IS_Sharpe", ascending=False).iloc[0]
BEST = Config(n_hold=int(g.n_hold), signal=g.signal, trend_filter=bool(g.trend_filter), top_liquid=500)


def fmt(d):
    return {k: round(float(v), 3) for k, v in d.items()}


# ---------- 1. Delisting stress ------------------------------------------
rows = []
for dr in [0.0, -0.3, -0.5, -1.0]:
    cfg = Config(**{**BEST.__dict__, "delist_ret": dr})
    for label, start in [("OOS", OOS_START), ("FULL", "2010-01-01")]:
        s, to, _ = run(cfg, data, start=start)
        rows.append({"delist_return": dr, "period": label, **fmt(summary(s, to))})
dl = pd.DataFrame(rows)
dl.to_csv(RES / "delisting_sensitivity.csv", index=False)
print(dl.to_string())

# how often the strategy actually held a stock that later stopped trading for good
traded = r.notna()
last_trade = traded[::-1].idxmax()
dead = last_trade[last_trade < r.index[-1] - pd.Timedelta(days=30)]
_, to, hold = run(BEST, data)
dates = sorted(hold)
hit = sum(1 for k, d in enumerate(dates) for n in hold[d]
          if n in dead.index and d <= dead[n] < (dates[k + 1] if k + 1 < len(dates) else r.index[-1]))
print("positions that stopped trading while held:", hit, "of", sum(len(v) for v in hold.values()))

# ---------- 2. Capacity --------------------------------------------------
# Trade per name at each rebalance: new weight minus the drifted old weight.
adv = tv.rolling(63, min_periods=20).median()
vol = r.rolling(63, min_periods=20).std()
trades = []
w_prev = pd.Series(dtype=float)
for k, d in enumerate(dates):
    names = hold[d]
    w_new = pd.Series(1.0 / len(names), index=names) if names else pd.Series(dtype=float)
    allnames = w_new.index.union(w_prev.index)
    dw = (w_new.reindex(allnames, fill_value=0) - w_prev.reindex(allnames, fill_value=0)).abs()
    sig = r.index[r.index.get_loc(d) - 1]                  # information as of the signal date
    for n, x in dw[dw > 1e-9].items():
        trades.append({"date": d, "name": n, "dw": x, "adv": adv.at[sig, n], "vol": vol.at[sig, n]})
    nxt = dates[k + 1] if k + 1 < len(dates) else r.index[-1]
    if len(w_new):
        gr = (1 + r.loc[d:nxt].iloc[1:][w_new.index].fillna(0)).prod()
        w_prev = (w_new * gr) / (w_new * gr).sum()
tr = pd.DataFrame(trades).dropna()
tr = tr[tr.date >= OOS_START]
years = (r.index[-1] - pd.Timestamp(OOS_START)).days / 365.25

cap_rows = []
for aum_cr in [10, 50, 100, 250, 500, 1000, 2500]:
    aum = aum_cr * 1e7
    size = tr.dw * aum
    part = size / tr.adv
    row = {"aum_crore": aum_cr, "median_trade_pct_adv": round(float(part.median() * 100), 2),
           "trades_over_10pct_adv_pct": round(float((part > 0.10).mean() * 100), 1)}
    for k in [0.5, 1.0]:                                   # impact coefficient: mid and conservative
        impact = k * tr.vol * np.sqrt(part)                # fraction of trade value
        bps = float((impact * size).sum() / size.sum() * 1e4)   # value-weighted, one-way
        s, to_, _ = run(Config(**{**BEST.__dict__, "cost_bps": 20 + bps}), data, start=OOS_START)
        sm = summary(s, to_)
        row.update({f"impact_bps_k{k}": round(bps, 1), f"OOS_CAGR_k{k}": round(float(sm["CAGR"]), 3),
                    f"OOS_Sharpe_k{k}": round(float(sm["Sharpe"]), 3)})
    cap_rows.append(row)
cap = pd.DataFrame(cap_rows)
cap.to_csv(RES / "capacity.csv", index=False)
print(cap.to_string())

# ---------- 3. Investable momentum index fund ----------------------------
f = RAW / "uti_nifty200_momentum30_direct.json"
if not f.exists():
    with urllib.request.urlopen("https://api.mfapi.in/mf/148703", timeout=60) as u:
        f.write_bytes(u.read())
nav = pd.DataFrame(json.loads(f.read_text())["data"])
nav = pd.Series(nav.nav.astype(float).values, index=pd.to_datetime(nav.date, dayfirst=True)).sort_index()
s, _, _ = run(BEST, data, start="2021-03-01")
ours = (1 + s).cumprod()
start = max(nav.index[0], ours.index[0]) + pd.offsets.MonthEnd(0)
end = min(nav.index[-1], ours.index[-1])
me = pd.date_range(start, end, freq="ME")
m = pd.DataFrame({"Strategy (price only, after 20 bps)": ours.reindex(ours.index.union(me)).ffill().reindex(me),
                  "UTI Nifty200 Momentum 30 fund (NAV)": nav.reindex(nav.index.union(me)).ffill().reindex(me),
                  "Nifty 500 (price)": bench.reindex(bench.index.union(me)).ffill().reindex(me)}).pct_change().dropna()
yrs = len(m) / 12
out = pd.DataFrame({"CAGR": (1 + m).prod() ** (1 / yrs) - 1,
                    "Vol": m.std() * np.sqrt(12),
                    "MaxDD": ((1 + m).cumprod() / (1 + m).cumprod().cummax() - 1).min(),
                    "Corr_with_strategy": m.corr().iloc[:, 0]}).round(3)
out["months"] = len(m)
out["period"] = f"{m.index[0]:%Y-%m}..{m.index[-1]:%Y-%m}"
out.to_csv(RES / "vs_momentum_index_fund.csv")
print(out.to_string())
