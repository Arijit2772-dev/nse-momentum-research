# Momentum in Indian Equities, Without Survivorship Bias

[![tests](https://github.com/Arijit2772-dev/nse-momentum-research/actions/workflows/tests.yml/badge.svg)](https://github.com/Arijit2772-dev/nse-momentum-research/actions/workflows/tests.yml)

**Interactive website: https://arijit2772-dev.github.io/nse-momentum-research/**

**Question.** Does cross-sectional momentum (buying recent winners) earn excess returns on NSE stocks
after realistic costs, and how much of the return reported by typical backtests is an artefact
of using *today's* index constituents?

**Short answer.**

1. **Survivorship bias nearly doubles momentum's apparent return.** The same top-25 momentum
   strategy makes **33.5% a year on today's Nifty 500 list** but **18.7% on the stocks that actually
   existed at each date** (2010–2026). Sharpe falls from 1.17 to 0.59.
2. **Bias-free, momentum still beats the market.** The variant chosen on 2010–2019 data earned
   **30.0% CAGR out-of-sample (2020–Dec 2026)**, Sharpe 0.93 (95% CI 0.03–1.83), against 13.8% for
   the Nifty 500 price index, after 20 bps one-way costs. All 12 variants tested had a positive
   out-of-sample Sharpe (0.55–0.98).
3. **But there is no alpha beyond known factors.** Against the IIM Ahmedabad Indian four-factor model,
   bias-free alpha is **1.0% a year, t = 0.25**: the return is explained by market, size and momentum
   exposure. On the biased data the same regression reports **10.1% alpha, t = 3.2**. A naive
   backtest would claim statistically significant alpha that does not exist.
4. **The edge is small-fund-sized.** With a square-root market-impact model the out-of-sample return
   falls to the index's level at roughly ₹100–500 crore of capital, depending on the impact coefficient.
   Over the life of a real Nifty 200 Momentum 30 index fund (May 2021–Nov 2026) the strategy returned
   23.8% a year against the fund's 12.6%, but with 29% volatility against 19%.

![Survivorship bias](results/survivorship_bias.png)

---

## 1. Data

| Source | What | Why |
|---|---|---|
| NSE daily bhavcopies, 2009–2026 (~4,500 files) | Close, previous close and traded value for **every** listed equity (EQ/BE/BZ series) | Includes stocks that were later delisted, suspended or dropped from indices, so the universe can be rebuilt as it actually was on each date |
| Yahoo Finance (`yfinance`) | Split-adjusted prices (no dividends) for today's Nifty 500 | (a) the "naive" biased universe, (b) ground truth for corporate-action adjustment |
| IIM Ahmedabad Indian Fama-French-Momentum factors | Monthly MF, SMB, HML, WML and risk-free rate | Factor attribution of returns |
| NSE index data | Nifty 500 index level | Benchmark and trend filter |
| mfapi.in | NAVs of the UTI Nifty 200 Momentum 30 Index Fund (direct, growth) | An investable momentum benchmark |

**Point-in-time universe.** On each rebalance date the investable set is the 500 stocks with the
highest median daily traded value over the previous six months, among stocks with a full 12-month
price history and at least ₹5 crore median daily traded value. Only information available on that
date is used.

**Renamed companies.** A company that changes its trading symbol keeps its ISIN (INFOSYSTCH → INFY,
CADILAHC → ZYDUSLIFE). Symbols that share an ISIN and never trade on the same day are linked into one
history (526 renames). Without this, every rename looks like a delisting followed by a new listing
with no price history.

**Corporate actions.** Bhavcopies before mid-2024 do not adjust the previous close for splits and
bonuses on the ex-date, so a 1:5 split looks like a −80% crash. Two layers fix this:

1. For stocks that still trade today, use Yahoo's split-adjusted returns.
2. For all other stocks, use a rule. NSE price bands cap most stocks at ±20% a day, so a drop below −25%
   whose size matches a standard split/bonus ratio (1.25, 4/3, 1.5, …, 2, 5, 10, 20…) within 8% is
   treated as a corporate action. Two exceptions are kept as real crashes:
   * drops that match no ratio;
   * drops (above −50%) on days with **more than 3× normal traded value**.

   The second rule exists because a bonus ex-date trades at about normal value (median 1.5× the
   prior 20-day median), while a real crash such as Yes Bank (2020), Adani (Feb 2023) or IndusInd
   (Mar 2025) trades at panic volume (median 6.7×).

**Validating the rule.** It was checked on surviving stocks, where Yahoo gives the truth: 396
one-day drops below −25%, of which 356 were corporate actions and 40 were real crashes
([`results/corporate_action_ablation.csv`](results/corporate_action_ablation.csv), `src/validate_ca_rule.py`).

| Rule | Precision | Recall | Real crashes kept |
|---|---|---|---|
| Ratio match only (8% tolerance) | 0.90 | 0.94 | 2 of 40 |
| **Ratio match + traded-value guard (used)** | **0.95** | **0.87** | **25 of 40** |

92% of the adjusted returns land within 3 percentage points of Yahoo's. The guard trades some
recall for keeping real crashes. A missed split shows up as a false *loss*, which works against the
strategy, so the remaining error is conservative. ETFs and fund units (ISIN prefix `INF`, 388
symbols) are excluded.

**Final universe.** 3,594 NSE equities, 939 of which stopped trading before Dec 2026.

## 2. Strategy and backtest

* **Signal:** 12-1 momentum, the return from 12 months ago to 1 month ago (skipping the latest month
  avoids short-term reversal). The variant `volmom` divides it by 12-month volatility.
* **Portfolio:** top *N* stocks, equal weight, rebalanced monthly.
* **Timing (no look-ahead):**
  * The signal is computed at the close of the last trading day of the month.
  * Trades execute at the close of the **next** trading day.
  * Returns are earned only after that.
* **Costs:** 20 bps one-way (40 bps round trip), charged on actual turnover; sensitivity tested up
  to 100 bps.
* **Optional trend filter:** hold cash when Nifty 500 is below its 200-day average.
* **Delisting:** if a held stock stops trading, its position is frozen at the last traded price
  until the next rebalance (stress-tested at −30%, −50% and −100% in 3.6).
* **Benchmarks:**
  * Nifty 500 price index.
  * An equal-weight portfolio of the same eligible universe. This is the fair comparison because it
    shares every data choice except the momentum signal.

**Avoiding overfitting.** The 12 variants (N ∈ {15, 25, 40} × signal ∈ {mom, volmom} × trend filter
on/off) are compared on **2010–2019 only**. The variant with the best in-sample Sharpe is then
evaluated on **2020–2026**, which was never used for any decision. All 12 out-of-sample results are
reported too, not just the selected one.

**Statistics:**
* Sharpe ratios assume a 6% risk-free rate, with 95% confidence intervals from a 21-day block
  bootstrap.
* Alpha comes from regressing monthly excess returns on the IIMA four-factor model, with
  Newey-West (3 lag) standard errors.

## 3. Results

### 3.1 The cost of survivorship bias (same strategy, same dates, 2010–2026)

| Strategy | Universe | CAGR | Sharpe | Max DD |
|---|---|---|---|---|
| Momentum top-25 (12-1) | Biased: today's Nifty 500 | 33.5% | 1.17 | −41% |
| Momentum top-25 (12-1) | **Point-in-time top-500 liquid** | **18.7%** | **0.59** | −52% |
| Equal-weight universe | Biased: today's Nifty 500 | 16.1% | 0.59 | −46% |
| Equal-weight universe | **Point-in-time top-500 liquid** | **9.6%** | **0.27** | −57% |

Both universes use price returns without dividends, so the comparison is like for like.
The biased universe adds about 14.8 percentage points a year to momentum and about 6.5 to a plain
equal-weight portfolio. Momentum suffers more because it concentrates in the small companies whose
rise is *why* they are in today's index.
Source: [`results/survivorship_bias.csv`](results/survivorship_bias.csv).

### 3.2 In-sample selection, out-of-sample test (bias-free universe)

![Equity curve and drawdown](results/pit/figures/equity_drawdown.png)

Selected on 2010–2019 Sharpe: **top 15, volatility-adjusted momentum, no trend filter.**

| Period | Portfolio | CAGR | Vol | Sharpe (95% CI) | Max DD | Turnover/yr |
|---|---|---|---|---|---|---|
| 2010–2019 (in-sample) | Momentum | 19.7% | 22.4% | 0.67 (−0.01–1.44) | −38% | 9.0× |
| | Equal-weight same universe | 3.3% | 19.9% | −0.04 | −49% | 2.2× |
| | Nifty 500 (price) | 9.1% | 15.1% | 0.27 | −32% | |
| **2020–2026 (out-of-sample)** | **Momentum** | **30.0%** | 26.1% | **0.93 (0.03–1.83)** | −45% | 10.0× |
| | Equal-weight same universe | 19.1% | 20.2% | 0.69 | −41% | 1.9× |
| | Nifty 500 (price) | 13.8% | 17.6% | 0.50 | −38% | |

![All variants](results/pit/figures/is_vs_oos.png)

**What the 12 variants show** ([`results/pit/grid_is_oos.csv`](results/pit/grid_is_oos.csv)):
* All 12 had a positive out-of-sample Sharpe (median 0.83).
* The in-sample ranking held up out-of-sample (rank correlation 0.63), so selection did not simply
  pick noise.
* The 200-day trend filter **lowered** Sharpe in all 6 pairs, both in- and out-of-sample. A likely
  reason: it moves to cash after crashes and misses V-shaped recoveries such as 2020.
* Volatility-adjusted momentum beat raw momentum in-sample at every portfolio size.

### 3.3 Transaction costs (out-of-sample)

| One-way cost | 0 bps | 10 | 20 (base) | 40 | 60 | 100 |
|---|---|---|---|---|---|---|
| CAGR | 32.6% | 31.3% | 30.0% | 27.4% | 24.9% | 20.0% |
| Sharpe | 1.01 | 0.97 | 0.93 | 0.85 | 0.77 | 0.61 |

At about 10× annual turnover each extra 10 bps of one-way cost removes about 1.3 points of CAGR.
Even at 100 bps the strategy stays ahead of the index.

### 3.4 Factor attribution (IIMA four-factor model, monthly, Mar 2010–Dec 2025)

| | Bias-free universe | Biased universe |
|---|---|---|
| CAPM alpha (annual) | 8.7% (t = 2.04) | 20.4% (t = 4.77) |
| **Four-factor alpha** | **1.0% (t = 0.25)** | **10.1% (t = 3.24)** |
| β market | 1.29 | 1.16 |
| β size (SMB) | 0.48 (t = 5.6) | 0.45 |
| β value (HML) | 0.18 (t = 2.4) | 0.24 |
| β momentum (WML) | 0.43 (t = 5.0) | 0.56 |
| R² | 0.72 | 0.73 |

The strategy's excess return is a combination of high market beta, a small-cap tilt and momentum
exposure. Once those are priced in, no significant alpha is left. The IIMA factors are themselves
built survivorship-bias-free, so regressing a *biased* backtest on them makes the bias look like
alpha. That is the clearest single demonstration of why the data work matters.
Sources: [`results/pit/factor_regression.csv`](results/pit/factor_regression.csv),
[`results/yf/factor_regression.csv`](results/yf/factor_regression.csv).

### 3.5 Calendar years (bias-free, selected strategy)

Momentum lost to the index in 2010, 2013, 2016, 2018, 2022 and 2025. The two worst were −17.9% in 2011
and −17.0% in 2016. Big years (2014, 2017, 2020, 2021) did most of the work, which is typical of
momentum. See [`results/pit/calendar_years.csv`](results/pit/calendar_years.csv).

### 3.6 Practitioner checks ([`src/extensions.py`](src/extensions.py))

**Delisting stress.** The base case values a stock that stops trading at its last price. Booking
−30%, −50% or −100% instead on the day after its last trade:

| Delisting return | 0% (base) | −30% | −50% | −100% |
|---|---|---|---|---|
| CAGR 2010–2026 | 23.9% | 23.3% | 22.9% | 21.8% |
| CAGR 2020–2026 (out-of-sample) | 30.0% | 30.0% | 30.0% | 30.0% |

Only 4 of 3,045 positions stopped trading while held, all before 2020. The liquidity screen keeps
the strategy away from most companies that later disappear.

**Capacity.** Each trade's market impact is modelled as k × daily volatility × √(trade size / median
daily traded value), on top of the 20 bps, with trade sizes taken from the actual rebalances
(out-of-sample):

| Capital | ₹10 Cr | ₹50 Cr | ₹100 Cr | ₹250 Cr | ₹500 Cr | ₹1,000 Cr |
|---|---|---|---|---|---|---|
| Median trade, % of daily traded value | 0.5% | 2.3% | 4.6% | 11.5% | 23% | 46% |
| CAGR, k = 0.5 | 27.4% | 24.3% | 22.0% | 17.5% | 12.7% | 6.2% |
| CAGR, k = 1 (conservative) | 24.9% | 18.8% | 14.4% | 6.2% | −2.5% | −13.6% |

The strategy buys 15 fast-rising, mostly mid- and small-cap stocks about ten times a year, so its
edge over the Nifty 500 (13.8%) is gone somewhere between ₹100 and ₹500 crore. A larger fund would
need more names, a turnover buffer or multi-day execution.

**An investable comparison.** The UTI Nifty 200 Momentum 30 Index Fund (direct plan) follows NSE's
momentum index on large and mid caps. Month-end values, May 2021–Nov 2026:

| | CAGR | Volatility | Max drawdown | Correlation with strategy |
|---|---|---|---|---|
| Strategy (price only, after 20 bps) | 23.8% | 29.4% | −39% | 1.00 |
| UTI Nifty 200 Momentum 30 fund (NAV, after fees, with dividends) | 12.6% | 18.5% | −29% | 0.69 |
| Nifty 500 (price) | 12.9% | 15.1% | −18% | 0.67 |

The gap is mostly size and concentration: 15 stocks from the top 500 by liquidity against 30
large and mid caps. It is not a like-for-like product comparison.

## 4. Limitations

* **No dividends.** All strategy returns are price returns, in both universes. The Nifty 500 benchmark
  is also a price index (about 1.2–1.5% a year of dividends missing). The IIMA factors include
  dividends, so the four-factor alphas above are understated by roughly the portfolio's dividend
  yield (about 1% a year). That does not change the conclusion: 1.0% + 1% is still far from significant.
* **Corporate actions are inferred, not looked up.** Precision is 0.96 and recall 0.86 on surviving
  stocks. Demergers and rights issues are not modelled. Exact exchange corporate-action records
  would replace the rule.
* **Delisting returns.** A delisted stock is frozen at its last traded price. The stress test in 3.6
  shows this barely matters here, because the strategy rarely holds such stocks.
* **Costs and capacity.** The base case is a flat 20 bps one-way. The impact model in 3.6 is a
  standard approximation, not a calibration to Indian order-book data.
* **Short sample, one dominant regime.** 2020–2024 was an unusually strong period for Indian mid
  and small caps. The out-of-sample Sharpe CI (0.13–1.89) is wide. December 2026 is a partial year.
* **Multiple testing.** 12 variants were compared. The selected variant's in-sample Sharpe is
  optimistically biased, which is why only its out-of-sample numbers are used for conclusions.
* **Universe definition.** "Top 500 by six-month median traded value" approximates, but is not
  identical to, the official Nifty 500 membership at each date.

## Next steps

* Exact corporate actions and dividends from exchange records.
* Liquidity-aware position sizing, so capacity grows beyond a small fund.
* Buffer rules (keep a holding until it drops out of the top 2N) to cut turnover.
* Momentum combined with quality or low-volatility filters.
* Deflated Sharpe ratio across all variants tested.

## 5. Reproduce

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python src/download.py            # today's Nifty 500 via yfinance (biased universe)
python src/build_panel.py
python src/download_bhav.py       # NSE bhavcopies 2009-today (~4,500 files, ~1 hour)
python src/download_factors.py    # IIMA factors
python src/build_pit.py           # point-in-time, corporate-action-adjusted panel
(cd src && python validate_ca_rule.py)   # corporate-action rule ablation
python src/experiments.py --source yf
python src/experiments.py --source pit
python src/bias_compare.py
python src/extensions.py          # delisting stress, capacity, momentum index fund
python src/export_site.py         # regenerate the website data (docs/data.js)
python -m pytest -q               # unit tests (synthetic data, no downloads needed)
```

## Repository layout

```
src/download*.py      data acquisition
src/build_panel.py    yfinance panel (biased universe)
src/build_pit.py      bhavcopy panel (bias-free) + corporate-action adjustment & validation
src/backtest.py       backtest engine (timing, costs, universe rules)
src/metrics.py        CAGR, Sharpe, drawdown, block bootstrap
src/experiments.py    in-/out-of-sample grid, cost sensitivity, factor regression, charts
src/bias_compare.py   biased vs point-in-time comparison
src/extensions.py     delisting stress, capacity, investable momentum fund
src/validate_ca_rule.py  corporate-action rule ablation against Yahoo
tests/                unit tests: look-ahead, trade timing, costs, delistings, CAGR, CA rule, renames
results/              all tables and figures
docs/                 the website (GitHub Pages), data generated by src/export_site.py
```
