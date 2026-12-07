"""Headline experiment: how much does survivorship bias inflate momentum results?

Runs identical strategies on
  (A) today's Nifty 500 constituents (yfinance)  -> survivorship-biased
  (B) point-in-time 500 most-traded NSE stocks    -> bias-free
over the same dates, and plots both.
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from backtest import Config, load_data, run  # noqa: E402
from metrics import summary  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
yf, pit = load_data("yf"), load_data("pit")

rows, curves = [], {}
for strat, base in [("Momentum top-25 (12-1)", Config()), ("Equal-weight universe", Config(universe="all"))]:
    for label, data, extra in [("Biased: today's Nifty 500", yf, {}),
                               ("Point-in-time top-500 liquid", pit, {"top_liquid": 500})]:
        cfg = Config(**{**base.__dict__, **extra})
        s, to, _ = run(cfg, data)
        s = s.loc["2010-02-01":]
        curves[(strat, label)] = s
        rows.append({"strategy": strat, "universe": label,
                     **{k: round(float(v), 3) for k, v in summary(s, to).items()}})
df = pd.DataFrame(rows)
df.to_csv(RES / "survivorship_bias.csv", index=False)
print(df.to_string())

fig, ax = plt.subplots(figsize=(10, 5))
for (strat, label), s in curves.items():
    ax.plot((1 + s).cumprod(), label=f"{strat} | {label}",
            ls="-" if "Momentum" in strat else ":", lw=1.6)
ax.set_yscale("log"); ax.grid(alpha=.3); ax.legend(fontsize=8)
ax.set_title("Same strategy, two universes: the cost of survivorship bias (2010-2026)")
ax.set_ylabel("Growth of 1 (log)")
fig.tight_layout(); fig.savefig(RES / "survivorship_bias.png", dpi=140)
