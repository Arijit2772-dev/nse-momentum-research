import numpy as np
import pandas as pd
import pytest

from metrics import summary


def test_cagr_uses_calendar_time():
    # 2x over exactly 3 calendar years, whatever the number of trading days
    idx = pd.bdate_range("2020-01-01", "2023-01-01")
    daily = pd.Series(2 ** (1 / (len(idx) - 1)) - 1, index=idx)
    daily.iloc[0] = 0.0
    yrs = (idx[-1] - idx[0]).days / 365.25                      # ~3 calendar years
    assert summary(daily)["CAGR"] == pytest.approx(2 ** (1 / yrs) - 1, rel=1e-9)


def test_max_drawdown():
    idx = pd.bdate_range("2020-01-01", periods=5)
    daily = pd.Series([0.0, 0.10, -0.50, 0.20, 0.0], index=idx)
    assert summary(daily)["MaxDD"] == pytest.approx(-0.5)
