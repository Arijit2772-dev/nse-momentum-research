"""Build a survivorship-bias-free, point-in-time panel from NSE bhavcopies.

* Universe: every equity (series EQ / BE / BZ) traded on NSE on each date,
  including stocks that later fell out of indices or were delisted.
* Returns: CLOSE / PREVCLOSE - 1. NSE adjusts PREVCLOSE on ex-dates for splits,
  bonuses and rights, so these are corporate-action-adjusted price returns.
  Regular cash dividends are NOT included (applies equally to all portfolios).
* Output (same layout as the yfinance panel):
    data/processed_pit/adj_close.parquet     synthetic adjusted price index
    data/processed_pit/traded_value.parquet  INR traded per day
    data/processed_pit/returns.parquet       daily returns (NaN on days a stock did not trade)
"""
import io
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
BHAV = ROOT / "data" / "bhav"
OUT = ROOT / "data" / "processed_pit"
OUT.mkdir(parents=True, exist_ok=True)
SERIES = {"EQ", "BE", "BZ"}
PRIORITY = {"EQ": 0, "BE": 1, "BZ": 2}


def parse(path: Path) -> pd.DataFrame | None:
    try:
        with zipfile.ZipFile(path) as z:
            raw = z.read(z.namelist()[0])
    except zipfile.BadZipFile:
        return None
    df = pd.read_csv(io.BytesIO(raw))
    df.columns = [c.strip() for c in df.columns]
    if "TckrSymb" in df.columns:  # new (UDiFF) format, from Jul-2024
        df = df.rename(columns={"TckrSymb": "SYMBOL", "SctySrs": "SERIES", "ClsPric": "CLOSE",
                                "PrvsClsgPric": "PREVCLOSE", "TtlTrfVal": "TOTTRDVAL"})
    if "ISIN" not in df.columns:  # bhavcopies before ~2011 have no ISIN column
        df["ISIN"] = np.nan
    df = df[df["SERIES"].astype(str).str.strip().isin(SERIES)].copy()
    df["SYMBOL"] = df["SYMBOL"].astype(str).str.strip()
    df["prio"] = df["SERIES"].str.strip().map(PRIORITY)
    df = df.sort_values("prio").drop_duplicates("SYMBOL")
    df["date"] = pd.Timestamp(path.stem)
    return df[["date", "SYMBOL", "ISIN", "CLOSE", "PREVCLOSE", "TOTTRDVAL"]]


def link_renames(long: pd.DataFrame) -> pd.DataFrame:
    """A company that changes its trading symbol keeps its ISIN (e.g. INFOSYSTCH -> INFY,
    CADILAHC -> ZYDUSLIFE). Without linking, the old symbol looks delisted and the new one
    has no history for a year. Symbols sharing an ISIN whose trading periods do not overlap
    are chained and relabelled with the latest symbol. (ISINs also change on face-value
    splits, so the symbol, not the ISIN, stays the column key.)"""
    rng = long.groupby("SYMBOL")["date"].agg(["min", "max"])
    nxt = {}
    for _, g in long.dropna(subset=["ISIN"]).groupby("ISIN"):
        syms = g["SYMBOL"].unique()
        if len(syms) < 2:
            continue
        r = rng.loc[syms].sort_values("min")
        if all(r["max"].iloc[i] < r["min"].iloc[i + 1] for i in range(len(r) - 1)):
            nxt.update(zip(r.index[:-1], r.index[1:]))
    final = {}
    for a in nxt:
        b, seen = a, {a}
        while b in nxt and nxt[b] not in seen:
            b = nxt[b]
            seen.add(b)
        final[a] = b
    print("linked renamed symbols:", len(final))
    long = long.copy()
    long["SYMBOL"] = long["SYMBOL"].replace(final)
    return long.sort_values("date").drop_duplicates(["date", "SYMBOL"], keep="last")


ETF_NAME = r"(?:BEES|ETF|GOLD|SILVER|LIQUID|NIFTY|SENSEX|BANKEX|GILT|CPSE|BHARAT22|MON100|MAFANG|NETF|IETF|INAV)"


def drop_funds(long: pd.DataFrame) -> pd.DataFrame:
    """ETFs / mutual-fund units trade in series EQ too. Their ISINs start with 'INF'
    (equity shares: 'INE'). Name patterns catch ETFs in early files with no ISIN."""
    isin = long.dropna(subset=["ISIN"]).groupby("SYMBOL")["ISIN"].agg(lambda x: x.astype(str).str.startswith("INF").any())
    fund_syms = set(isin[isin].index)
    fund_syms |= set(long.loc[long["SYMBOL"].str.contains(ETF_NAME, regex=True), "SYMBOL"].unique()) - set(isin[~isin].index)
    print("excluding ETF / fund symbols:", len(fund_syms))
    return long[~long["SYMBOL"].isin(fund_syms)]


# Split / bonus ratios expressed as PREVCLOSE / CLOSE on the ex-date.
# splits 1:2, 2:5, 1:4, 1:5, 1:10, 1:20 ...; bonus 1:2 (1.5), 1:1 (2), 2:1 (3), 3:1 (4)...
# Includes common combinations (e.g. 1:2 split + 1:1 bonus = 4, 1:10 split + 1:1 bonus = 20).
CA_FACTORS = np.array([1.25, 4 / 3, 1.4, 1.5, 5 / 3, 1.75, 2, 2.5, 3, 4, 5, 6, 8, 10, 15, 20, 25, 50, 100])
# Tolerance chosen on survivors (Yahoo = truth): 0.04 -> P .90 / R .82, 0.08 -> P .91 / R .95,
# >=0.12 adjusts ~all large drops (would erase genuine crashes of failing firms), so 0.08.
CA_TOL = 0.08
# Crash guard: on split/bonus ex-dates traded VALUE stays near normal (median 1.5x the prior
# 20-day median on survivors); genuine crashes trade at panic volume (median 6.7x). A moderate
# drop (> -50%) on > 3x normal traded value is kept as a real crash.
CRASH_TV_RATIO = 3.0


def adjust_corporate_actions(long: pd.DataFrame) -> pd.DataFrame:
    """Older bhavcopies do not adjust PREVCLOSE for splits/bonuses on the ex-date.
    NSE price bands cap most stocks at +/-20% a day, so a drop below -25% whose
    size matches a standard split/bonus ratio is treated as a corporate action.
    Drops that match no ratio are kept as genuine crashes."""
    long = long.sort_values(["SYMBOL", "date"])
    prior = long.groupby("SYMBOL")["TOTTRDVAL"].transform(
        lambda x: x.shift(1).rolling(20, min_periods=5).median())
    tv_ratio = (long["TOTTRDVAL"] / prior).values
    q = (long["PREVCLOSE"] / long["CLOSE"]).values
    cand = (long["ret"] < -0.25).values
    rel = np.abs(q[:, None] / CA_FACTORS[None, :] - 1)
    best = rel.argmin(axis=1)
    panic = (tv_ratio > CRASH_TV_RATIO) & (long["ret"].values > -0.5)
    match = cand & (rel[np.arange(len(q)), best] < CA_TOL) & ~panic
    f = CA_FACTORS[best]
    long.loc[match, "ret"] = long.loc[match, "CLOSE"] * f[match] / long.loc[match, "PREVCLOSE"] - 1
    print("corporate-action adjustments:", int(match.sum()),
          "| drops < -25% kept as real:", int((cand & ~match).sum()))
    return long


def yahoo_split_adjusted_returns() -> pd.DataFrame:
    """Daily split/bonus-adjusted (not dividend-adjusted) returns for today's
    Nifty 500 names from Yahoo; used as ground truth where the stock survives."""
    raw = ROOT / "data" / "raw"
    close = pd.concat([pd.read_parquet(p)["Close"] for p in sorted(raw.glob("stocks_*.parquet"))], axis=1)
    close.columns = [c.replace(".NS", "") for c in close.columns]
    return close.pct_change(fill_method=None)


def override_with_yahoo(long: pd.DataFrame) -> pd.DataFrame:
    yr = yahoo_split_adjusted_returns().stack().rename("yret")
    yr.index.names = ["date", "SYMBOL"]
    long = long.join(yr, on=["date", "SYMBOL"])
    has = long["yret"].notna()

    # --- validate the heuristic on stocks where Yahoo gives the truth -------
    v = long[has & (long["raw_ret"] < -0.25)]
    truth_ca = (v["yret"] - v["raw_ret"]).abs() > 0.10     # Yahoo says: not a real drop
    pred_ca = (v["ret"] - v["raw_ret"]).abs() > 1e-9       # heuristic adjusted it
    tp = int((truth_ca & pred_ca).sum()); fp = int((~truth_ca & pred_ca).sum())
    fn = int((truth_ca & ~pred_ca).sum()); tn = int((~truth_ca & ~pred_ca).sum())
    good = (v.loc[truth_ca & pred_ca, "ret"] - v.loc[truth_ca & pred_ca, "yret"]).abs() < 0.03
    report = {"drops_below_-25pct_on_survivors": len(v), "true_corporate_actions": int(truth_ca.sum()),
              "heuristic_TP": tp, "FP": fp, "FN": fn, "TN": tn,
              "precision": round(tp / max(tp + fp, 1), 3), "recall": round(tp / max(tp + fn, 1), 3),
              "adjusted_within_3pct_of_yahoo": round(float(good.mean()) if len(good) else float("nan"), 3)}
    print("heuristic validation vs Yahoo:", report)
    pd.Series(report).to_csv(ROOT / "results" / "corporate_action_validation.csv")

    long.loc[has, "ret"] = long.loc[has, "yret"]
    print(f"returns from Yahoo (survivors): {has.mean():.1%} of rows; "
          f"bhavcopy+heuristic (others): {(~has).mean():.1%}")
    return long.drop(columns="yret")


def main():
    files = sorted(BHAV.glob("*.zip"))
    with ProcessPoolExecutor() as ex:
        frames = [f for f in ex.map(parse, files, chunksize=50) if f is not None]
    long = pd.concat(frames, ignore_index=True)
    long = link_renames(long)
    long = drop_funds(long)
    long["raw_ret"] = long["CLOSE"] / long["PREVCLOSE"] - 1
    long["ret"] = long["raw_ret"]
    long = adjust_corporate_actions(long)
    long = override_with_yahoo(long)
    print("rows:", len(long), "symbols:", long.SYMBOL.nunique(), "dates:", long.date.nunique())

    ret = long.pivot(index="date", columns="SYMBOL", values="ret").sort_index()
    tv = long.pivot(index="date", columns="SYMBOL", values="TOTTRDVAL").sort_index()

    # Data quality: PREVCLOSE adjustments occasionally fail -> absurd jumps.
    bad_up = ret > 3.0                      # > +300% in a day: treat as bad tick
    print("masked >+300% daily moves:", int(bad_up.sum().sum()))
    print("kept moves < -80% (real crashes count):", int((ret < -0.8).sum().sum()))
    ret = ret.mask(bad_up)

    # Synthetic adjusted price index; NaN on days the stock did not trade.
    traded = ret.notna()
    idx = (1 + ret.fillna(0)).cumprod()
    first = traded.idxmax()
    for c in idx.columns:          # blank out before first trade
        idx.loc[:first[c] - pd.Timedelta(days=1), c] = np.nan
    idx = idx.where(traded).ffill(limit=5)  # tolerate short trading gaps
    idx.to_parquet(OUT / "adj_close.parquet")
    ret.to_parquet(OUT / "returns.parquet")   # exact daily returns, incl. the day a stock resumes after a long halt
    tv.to_parquet(OUT / "traded_value.parquet")

    last_seen = traded[::-1].idxmax()
    gone = (last_seen < ret.index[-1] - pd.Timedelta(days=30)).sum()
    print("symbols that stopped trading before today (delisted/renamed/suspended):", int(gone))
    print("panel:", idx.shape)
    import json
    (ROOT / "results" / "universe_stats.json").write_text(json.dumps(
        {"stocks": int(idx.shape[1]), "stopped_trading": int(gone), "bhavcopy_files": len(files),
         "first_date": str(ret.index[0].date()), "last_date": str(ret.index[-1].date())}, indent=2))


if __name__ == "__main__":
    main()
