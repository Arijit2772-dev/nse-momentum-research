"""Ablation of the corporate-action rule: ratio match alone vs ratio match + traded-value guard,
scored against Yahoo's split-adjusted returns on surviving stocks.
Writes results/corporate_action_ablation.csv."""
from concurrent.futures import ProcessPoolExecutor

import pandas as pd

import build_pit as bp


def score(long):
    yr = bp.yahoo_split_adjusted_returns().stack().rename("yret")
    yr.index.names = ["date", "SYMBOL"]
    v = long.join(yr, on=["date", "SYMBOL"])
    v = v[v["yret"].notna() & (v["raw_ret"] < -0.25)]
    truth = (v["yret"] - v["raw_ret"]).abs() > 0.10
    pred = (v["ret"] - v["raw_ret"]).abs() > 1e-9
    tp, fp = int((truth & pred).sum()), int((~truth & pred).sum())
    fn, tn = int((truth & ~pred).sum()), int((~truth & ~pred).sum())
    ok = (v.loc[truth & pred, "ret"] - v.loc[truth & pred, "yret"]).abs() < 0.03
    return {"drops": len(v), "true_corporate_actions": int(truth.sum()), "real_crashes": tn + fp,
            "precision": round(tp / max(tp + fp, 1), 3), "recall": round(tp / max(tp + fn, 1), 3),
            "real_crashes_kept": tn, "within_3pct_of_yahoo": round(float(ok.mean()), 3)}


if __name__ == "__main__":
    with ProcessPoolExecutor() as ex:
        frames = [f for f in ex.map(bp.parse, sorted(bp.BHAV.glob("*.zip")), chunksize=50) if f is not None]
    long = bp.drop_funds(bp.link_renames(pd.concat(frames, ignore_index=True)))
    long["raw_ret"] = long["CLOSE"] / long["PREVCLOSE"] - 1
    rows = []
    for label, ratio in [("ratio match only", float("inf")), ("ratio match + traded-value guard (used)", bp.CRASH_TV_RATIO)]:
        bp.CRASH_TV_RATIO = ratio
        x = long.copy()
        x["ret"] = x["raw_ret"]
        rows.append({"rule": label, **score(bp.adjust_corporate_actions(x))})
    out = pd.DataFrame(rows)
    out.to_csv(bp.ROOT / "results" / "corporate_action_ablation.csv", index=False)
    print(out.to_string())
