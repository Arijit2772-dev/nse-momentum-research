"""Corporate-action inference, rename linking and fund exclusion on hand-made bhavcopy rows."""
import numpy as np
import pandas as pd

from build_pit import adjust_corporate_actions, drop_funds, link_renames


def rows(sym, closes, isin="INE000A01011", start="2020-01-01", tv=1e8):
    d = pd.bdate_range(start, periods=len(closes))
    c = np.array(closes, float)
    prev = np.r_[c[0], c[:-1]]
    tvs = np.full(len(c), tv) if np.isscalar(tv) else np.array(tv, float)
    df = pd.DataFrame({"date": d, "SYMBOL": sym, "ISIN": isin, "CLOSE": c, "PREVCLOSE": prev, "TOTTRDVAL": tvs})
    df["ret"] = df.CLOSE / df.PREVCLOSE - 1
    return df


def test_split_is_adjusted():
    df = rows("ABC", [100] * 25 + [50.5, 51])                  # 1:2 split, unadjusted PREVCLOSE
    out = adjust_corporate_actions(df)
    assert abs(out.ret.iloc[25] - 0.01) < 1e-9


def test_crash_on_heavy_volume_is_kept():
    tv = [1e8] * 25 + [9e8]                                    # 9x normal volume: real selling
    df = rows("CRASH", [100] * 25 + [66], tv=tv)               # -34%, near a 1.5 bonus ratio
    out = adjust_corporate_actions(df)
    assert abs(out.ret.iloc[25] + 0.34) < 1e-9


def test_drop_matching_no_ratio_is_kept():
    # PREVCLOSE/CLOSE = 2.75 is more than 8% away from both 2.5 and 3: a real -64% fall
    out = adjust_corporate_actions(rows("FALL", [100] * 25 + [100 / 2.75]))
    assert abs(out.ret.iloc[25] - (1 / 2.75 - 1)) < 1e-9


def test_rename_is_linked():
    old = rows("OLDNAME", [10, 11, 12], start="2020-01-01")
    new = rows("NEWNAME", [12, 13], start="2020-01-06")
    other = rows("OTHER", [5, 5, 5], isin="INE999Z01019", start="2020-01-01")
    out = link_renames(pd.concat([old, new, other], ignore_index=True))
    assert set(out.SYMBOL) == {"NEWNAME", "OTHER"}
    assert (out.SYMBOL == "NEWNAME").sum() == 5


def test_overlapping_symbols_are_not_linked():
    a = rows("A", [10, 11, 12])
    b = rows("B", [20, 21, 22])                                 # same ISIN, same dates: not a rename
    out = link_renames(pd.concat([a, b], ignore_index=True))
    assert set(out.SYMBOL) == {"A", "B"}


def test_etfs_dropped():
    eq = rows("RELIANCE", [1, 1])
    etf = rows("NIFTYBEES", [1, 1], isin="INF204K01ZH0")
    old_etf = rows("GOLDBEES", [1, 1], isin=np.nan)
    out = drop_funds(pd.concat([eq, etf, old_etf], ignore_index=True))
    assert set(out.SYMBOL) == {"RELIANCE"}
