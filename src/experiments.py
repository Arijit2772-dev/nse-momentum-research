"""Run the research: in-sample selection, out-of-sample test, robustness, charts."""
import itertools
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from backtest import Config, load_data, run  # noqa: E402
from metrics import block_bootstrap_sharpe, drawdown, summary  # noqa: E402

import argparse

ap = argparse.ArgumentParser()
ap.add_argument("--source", default="yf", choices=["yf", "pit"])
args = ap.parse_args()
SRC = args.source
UNI = {"top_liquid": 500} if SRC == "pit" else {}   # PIT: 500 most-traded stocks at each date

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results" / SRC
FIG = RES / "figures"
FIG.mkdir(parents=True, exist_ok=True)

IS_END, OOS_START = "2019-12-31", "2020-01-01"
data = load_data(SRC)
px, tv, r, bench = data


def fmt(d):
    return {k: round(float(v), 3) for k, v in d.items()}


# ---------- 1. In-sample grid (2010-2019) --------------------------------
grid = list(itertools.product([15, 25, 40], ["mom", "volmom"], [False, True]))
rows = []
for n, sig, tf in grid:
    cfg = Config(n_hold=n, signal=sig, trend_filter=tf, **UNI)
    s_is, to_is, _ = run(cfg, data, end=IS_END)
    s_oos, to_oos, _ = run(cfg, data, start=OOS_START)
    rows.append({"n_hold": n, "signal": sig, "trend_filter": tf,
                 **{f"IS_{k}": v for k, v in fmt(summary(s_is, to_is)).items()},
                 **{f"OOS_{k}": v for k, v in fmt(summary(s_oos, to_oos)).items()}})
    print(rows[-1])
grid_df = pd.DataFrame(rows)
grid_df.to_csv(RES / "grid_is_oos.csv", index=False)

best = grid_df.sort_values("IS_Sharpe", ascending=False).iloc[0]
BEST = Config(n_hold=int(best.n_hold), signal=best.signal, trend_filter=bool(best.trend_filter), **UNI)
print("Selected in-sample:", BEST)

# ---------- 2. Benchmarks ------------------------------------------------
ew_cfg = Config(universe="all", **UNI)
series = {}
for label, (a, b) in {"IS": ("2010-01-01", IS_END), "OOS": (OOS_START, None), "FULL": ("2010-01-01", None)}.items():
    s, to, _ = run(BEST, data, start=a, end=b)
    e, eto, _ = run(ew_cfg, data, start=a, end=b)
    n500 = bench.pct_change().loc[s.index[0]:s.index[-1]]
    series[label] = (s, to, e, eto, n500)

summ = []
for label, (s, to, e, eto, n500) in series.items():
    lo, hi = block_bootstrap_sharpe(s)
    summ.append({"period": label, "portfolio": "Momentum (selected)", **fmt(summary(s, to)),
                 "Sharpe_CI_lo": round(lo, 2), "Sharpe_CI_hi": round(hi, 2)})
    summ.append({"period": label, "portfolio": "Equal-weight same universe", **fmt(summary(e, eto))})
    summ.append({"period": label, "portfolio": "Nifty 500 (price index)", **fmt(summary(n500))})
summ_df = pd.DataFrame(summ)
summ_df.to_csv(RES / "summary.csv", index=False)
print(summ_df.to_string())

# ---------- 3. Cost sensitivity (OOS) ----------------------------------
cost_rows = []
for c in [0, 10, 20, 40, 60, 100]:
    s, to, _ = run(Config(**{**BEST.__dict__, "cost_bps": c}), data, start=OOS_START)
    cost_rows.append({"one_way_cost_bps": c, **fmt(summary(s, to))})
pd.DataFrame(cost_rows).to_csv(RES / "cost_sensitivity.csv", index=False)

# ---------- 4. Calendar-year returns ------------------------------------
s, to, e, eto, n500 = series["FULL"]
yr = pd.DataFrame({"Momentum": (1 + s).groupby(s.index.year).prod() - 1,
                   "EqualWeight": (1 + e).groupby(e.index.year).prod() - 1,
                   "Nifty500": (1 + n500).groupby(n500.index.year).prod() - 1}).round(3)
yr.to_csv(RES / "calendar_years.csv")
print(yr.to_string())

# ---------- 5. Charts ---------------------------------------------------
fig, ax = plt.subplots(2, 1, figsize=(10, 7), sharex=True, gridspec_kw={"height_ratios": [3, 1.3]})
for lbl, x in [("Momentum (selected)", s), ("Equal-weight same universe", e), ("Nifty 500 (price)", n500)]:
    ax[0].plot((1 + x.fillna(0)).cumprod(), label=lbl)
    ax[1].plot(drawdown(x.fillna(0)), label=lbl)
ax[0].set_yscale("log"); ax[0].set_ylabel("Growth of 1 (log)")
ax[0].axvline(pd.Timestamp(OOS_START), color="k", ls="--", lw=1)
ax[0].text(pd.Timestamp(OOS_START), ax[0].get_ylim()[1] * 0.6, "  out-of-sample →", fontsize=9)
ax[0].legend(); ax[1].set_ylabel("Drawdown"); ax[0].grid(alpha=.3); ax[1].grid(alpha=.3)
ax[0].set_title(f"NSE momentum, top {BEST.n_hold}, {BEST.signal}, trend filter={BEST.trend_filter}, {BEST.cost_bps:.0f} bps one-way")
fig.tight_layout(); fig.savefig(FIG / "equity_drawdown.png", dpi=140)

fig, ax = plt.subplots(figsize=(8, 4))
g = grid_df.copy(); g["label"] = g.apply(lambda x: f"{x.n_hold}/{x.signal}/{'TF' if x.trend_filter else '-'}", axis=1)
ax.scatter(g.IS_Sharpe, g.OOS_Sharpe)
for _, x in g.iterrows():
    ax.annotate(x.label, (x.IS_Sharpe, x.OOS_Sharpe), fontsize=7)
ax.set_xlabel("In-sample Sharpe (2010-19)"); ax.set_ylabel("Out-of-sample Sharpe (2020-)")
ax.set_title("All 12 variants: in-sample vs out-of-sample"); ax.grid(alpha=.3)
fig.tight_layout(); fig.savefig(FIG / "is_vs_oos.png", dpi=140)
print("done")

# ---------- 6. Factor regression vs IIMA Indian 4-factor model -------------
import statsmodels.api as sm  # noqa: E402

ff = pd.read_csv(ROOT / "data" / "factors" / "iima_4f_monthly.csv", na_values="NA")
ff["Date"] = pd.PeriodIndex(ff["Date"], freq="M")
ff = ff.set_index("Date").dropna() / 100.0
s_full, *_ = series["FULL"]
mret = (1 + s_full).groupby(s_full.index.to_period("M")).prod() - 1
df = pd.concat([mret.rename("R"), ff], axis=1, join="inner")
df = df.iloc[1:]  # drop partial first month
y = df["R"] - df["RF"]
reg_rows = []
for name, cols in [("CAPM", ["MF"]), ("4-factor", ["MF", "SMB", "HML", "WML"])]:
    m = sm.OLS(y, sm.add_constant(df[cols])).fit(cov_type="HAC", cov_kwds={"maxlags": 3})
    row = {"model": name, "alpha_annual": round(m.params["const"] * 12, 4),
           "alpha_t": round(m.tvalues["const"], 2), "R2": round(m.rsquared, 3),
           "months": int(m.nobs), "period": f"{df.index[0]}..{df.index[-1]}"}
    for c in cols:
        row[f"beta_{c}"] = round(m.params[c], 3)
        row[f"t_{c}"] = round(m.tvalues[c], 2)
    reg_rows.append(row)
reg = pd.DataFrame(reg_rows)
reg.to_csv(RES / "factor_regression.csv", index=False)
print(reg.to_string())
