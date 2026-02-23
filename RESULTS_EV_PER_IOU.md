# LP Expected Value per $ OI: Results and Model Description

## 1. Objective

We investigate Jupiter's JLP pool from the **liquidity provider's (LP's) perspective**.
Every open perpetual position is an "IOU" — a contingent claim the pool has written to
a trader. When the position closes, the LP either collects (trader lost) or pays out
(trader won). We estimate the **expected value (EV) to the LP per dollar of open
interest**, conditional on market regime, volatility, pool imbalance, and other factors.

The central question: **is pool imbalance bad for LPs?** GMX assumes it is and
penalises skewed pools with funding adjustments. JLP is persistently imbalanced
(long-heavy) yet performs well. This analysis tests that assumption empirically.

---

## 2. Data

| Source | Records | Description |
|--------|---------|-------------|
| `jupiterChainHistory.json` | 365 daily snapshots | Per-market OI, realized PnL, fees, volume, leverage |
| `JLPMarketData.json` | 77835 snapshots | Per-market prices (used for volatility and regime) |
| `Liquidations.json` | 1290058 events | Per-event liquidation data (market, side, notional) |
| `fear_greed.csv` | 400 daily values | Crypto Fear & Greed Index (alternative.me) |

**Analysis panel:** 1089 observations across 3 markets (SOL, WETH, WBTC)
and 363 trading days.

---

## 3. Definitions

### 3.1 LP PnL from Trading

From `jupiterChainHistory`, each market-day provides:

- `realizedPnL`: aggregate trader PnL (negative = traders lost money)
- `totalFeesUSD`: fees paid by traders on that day
- `realizedNetPnl`: trader PnL net of fees = `realizedPnL` − `totalFeesUSD`

The LP is the counterparty, so:

$$
\text{LP PnL}_{m,t} \;=\; -\,\text{realizedNetPnl}_{m,t} \;=\; \text{totalFeesUSD}_{m,t} \;-\; \text{realizedPnL}_{m,t}
$$

When traders lose money (realizedPnL < 0), LP PnL is positive (fees **plus** the
absolute value of trader losses). When traders profit, LP PnL can turn negative if
profits exceed fees.

### 3.2 EV per $ OI

$$
\text{EV}_{\text{OI},\,m,t} \;=\; \frac{\text{LP PnL}_{m,t}}{\text{OI}_{m,t}}
$$

where $ \text{OI}_{m,t} = \text{OI}^{\text{long}}_{m,t} + \text{OI}^{\text{short}}_{m,t} $
is the total open interest for market $m$ on day $t$.

We report this in **basis points per day** (multiply by 10,000). A value of 5 bps/day
means the LP earns 5 / 10,000 = 0.05% of outstanding OI per day from position closures.

### 3.3 Imbalance

$$
\text{Imbalance}_{m,t} \;=\; \frac{\text{OI}^{\text{long}}_{m,t} - \text{OI}^{\text{short}}_{m,t}}{\text{OI}^{\text{long}}_{m,t} + \text{OI}^{\text{short}}_{m,t}}
$$

Ranges from $-1$ (all short) to $+1$ (all long). A value of $0$ is perfectly balanced.
JLP pools are typically long-biased (Imbalance $> 0$).

### 3.4 Market Regime (Fear & Greed Index)

Regime is defined using the **Crypto Fear & Greed Index** (alternative.me), a daily
composite of market volatility, momentum, social media sentiment, surveys, and BTC
dominance. The index ranges from 0 (extreme fear) to 100 (extreme greed).

| Regime | Condition |
|--------|-----------|
| **Fear** | F&G Index < 30 |
| **Neutral** | 30 ≤ F&G Index ≤ 60 |
| **Greed** | F&G Index > 60 |

Unlike a per-asset 7-day return, the F&G Index captures **market-wide sentiment**
and is the same across all three markets on any given day.

### 3.5 Volatility

**7-day annualized realized volatility:**

$$
\sigma_{7d} \;=\; \text{std}\bigl(\ln(P_t / P_{t-1})\bigr)_{[t-6,\,t]} \;\times\; \sqrt{365}
$$

Computed from daily average spot prices (from `JLPMarketData`).

### 3.6 Liquidation Intensity

$$
\text{Liq/OI}_{m,t} \;=\; \frac{\sum \text{liquidation notional}_{m,t}}{\text{OI}_{m,t}}
$$

Daily aggregate liquidation notional (USD) divided by total OI, capturing the
fraction of positions force-closed on that day.

### 3.7 Other Controls

- **Average Leverage:** position-count-weighted average of long and short leverage.
- **Turnover:** daily volume / OI — a proxy for position closure rate.
- **Market fixed effects:** dummy variables for SOL and WETH (WBTC is reference).

---

## 4. Descriptive Statistics

### 4.1 EV per $ OI (bps / day)

| Stat | Overall | SOL | WETH | WBTC |
|------|---------|-----|------|------|
| Mean | 14.25 | 24.52 | 14.13 | 4.09 |
| Std  | 137.10 | 154.68 | 164.61 | 72.56 |
| N    | 1089 | 363 | 363 | 363 |

### 4.2 EV per $ OI by Regime

| Regime | Mean (bps) | Std | N |
|--------|-----------|-----|---|
| Fear (F&G < 30) | 39.78 | 162.51 | 387 |
| Neutral (30-60) | 10.67 | 108.17 | 402 |
| Greed (F&G > 60) | -13.90 | 130.21 | 300 |

### 4.3 Imbalance

| Market | Mean | Std | Min | Max |
|--------|------|-----|-----|-----|
| SOL | 0.749 | 0.122 | 0.308 | 0.935 |
| WETH | 0.513 | 0.204 | -0.365 | 0.853 |
| WBTC | 0.637 | 0.150 | 0.168 | 0.925 |

---

## 5. Charts

All charts are saved in `charts/`.

### 5.1 Fear & Greed Index Over Time

![Fear & Greed Index](charts/fng_timeseries.png)

### 5.2 EV Time Series (7-day rolling median)

![EV Time Series](charts/ev_timeseries.png)

### 5.3 EV by Regime

![EV by Regime (box)](charts/ev_by_regime_box.png)

![EV by Regime (bar, ±95% CI)](charts/ev_by_regime_bar.png)

### 5.4 EV by Regime x Market

![EV by Regime and Market](charts/ev_by_regime_market.png)

### 5.5 Imbalance vs EV

![Imbalance vs EV](charts/imbalance_vs_ev.png)

### 5.6 Imbalance Over Time

![Imbalance Time Series](charts/imbalance_timeseries.png)

### 5.7 Liquidation Intensity vs EV

![Liquidation vs EV](charts/liq_vs_ev.png)

### 5.8 Volatility vs EV

![Volatility vs EV](charts/vol_vs_ev.png)

### 5.9 Correlation Heatmap

![Correlation Heatmap](charts/correlation_heatmap.png)

---

## 6. Regression Model

### 6.1 Specification

We estimate two OLS models with Newey-West (HAC) standard errors (7 lags) to account
for serial correlation in the panel:

**Model 1 — Main Effects:**

$$
\text{EV}_{\text{OI}} = \beta_0
  + \beta_1 \cdot \text{Imbalance}
  + \beta_2 \cdot \text{Imbalance}^2
  + \beta_3 \cdot \sigma_{7d}
  + \beta_4 \cdot \mathbb{1}_{\text{Greed}}
  + \beta_5 \cdot \mathbb{1}_{\text{Fear}}
  + \beta_6 \cdot \text{Liq/OI}
  + \beta_7 \cdot \bar{L}
  + \beta_8 \cdot \text{Turnover}
  + \gamma_m
  + \varepsilon
$$

**Model 2 — With Imbalance × Regime Interactions:**

$$
\text{EV}_{\text{OI}} = \text{(Model 1)}
  + \beta_9 \cdot \text{Imbalance} \times \mathbb{1}_{\text{Greed}}
  + \beta_{10} \cdot \text{Imbalance} \times \mathbb{1}_{\text{Fear}}
  + \varepsilon
$$

where:
- $\sigma_{7d}$ = 7-day annualized realized volatility
- $\mathbb{1}_{\text{Greed}}, \mathbb{1}_{\text{Fear}}$ = regime indicator variables from F&G Index (Neutral is reference)
- $\text{Liq/OI}$ = daily liquidation notional / total OI
- $\bar{L}$ = weighted average leverage
- $\text{Turnover}$ = daily volume / OI
- $\gamma_m$ = market fixed effects (SOL, WETH dummies; WBTC reference)

### 6.2 Model 1 Results

| Variable | Coeff (bps) | Std Err | t-stat | p-value | Sig |
|----------|------------|---------|--------|---------|-----|
| Intercept | +22.1976 | 22.6518 | 0.98 | 0.3271 |  |
| Imbalance | -123.6303 | 57.1696 | -2.16 | 0.0306 | * |
| Imbalance² | +128.2505 | 60.3356 | 2.13 | 0.0335 | * |
| Volatility (7d ann.) | -58.7325 | 29.9813 | -1.96 | 0.0501 |  |
| Greed regime | -18.9302 | 9.1496 | -2.07 | 0.0385 | * |
| Fear regime | +34.7320 | 11.0461 | 3.14 | 0.0017 | ** |
| Liquidations / OI | +520.6561 | 96.2966 | 5.41 | 0.0000 | *** |
| Avg leverage | +0.0186 | 0.1098 | 0.17 | 0.8656 |  |
| Turnover (vol/OI) | -21.9769 | 11.7635 | -1.87 | 0.0617 |  |
| Market: SOL | +25.3172 | 11.9988 | 2.11 | 0.0349 | * |
| Market: WETH | -27.2207 | 8.6609 | -3.14 | 0.0017 | ** |

R² = 0.4841, Adj R² = 0.4793, N = 1089

### 6.3 Model 2 Results (Imbalance × Regime Interactions)

| Variable | Coeff (bps) | Std Err | t-stat | p-value | Sig |
|----------|------------|---------|--------|---------|-----|
| Intercept | +0.9421 | 22.5964 | 0.04 | 0.9667 |  |
| Imbalance | -96.1493 | 56.4337 | -1.70 | 0.0884 |  |
| Imbalance² | +133.4463 | 57.7472 | 2.31 | 0.0208 | * |
| Volatility (7d ann.) | -59.3779 | 28.7149 | -2.07 | 0.0387 | * |
| Greed regime | +14.7259 | 33.9056 | 0.43 | 0.6641 |  |
| Fear regime | +81.7740 | 26.4323 | 3.09 | 0.0020 | ** |
| Liquidations / OI | +521.1381 | 96.2104 | 5.42 | 0.0000 | *** |
| Avg leverage | +0.0250 | 0.1067 | 0.23 | 0.8150 |  |
| Turnover (vol/OI) | -21.5314 | 11.5817 | -1.86 | 0.0630 |  |
| Market: SOL | +26.1009 | 11.6893 | 2.23 | 0.0256 | * |
| Market: WETH | -28.9608 | 9.1661 | -3.16 | 0.0016 | ** |
| Imbalance × Greed | -49.6662 | 42.9676 | -1.16 | 0.2477 |  |
| Imbalance × Fear | -78.2697 | 45.9786 | -1.70 | 0.0887 |  |

R² = 0.4859, Adj R² = 0.4802, N = 1089

---

## 7. Interpretation

### 7.1 Is Imbalance Bad for LPs?

The key question. In Model 1:

- **Imbalance coefficient (β₁):** -123.6303 bps (t = -2.16, p = 0.0306)
- **Imbalance² coefficient (β₂):** +128.2505 bps (t = 2.13, p = 0.0335)

**The imbalance coefficient is statistically significant** (p < 0.05), suggesting that pool imbalance does have a measurable linear effect on LP EV per dollar of OI after controlling for other factors.

**However, the relationship is U-shaped (quadratic).** The negative linear coefficient
(-123.6 bps) combined with the positive quadratic coefficient
(+128.3 bps) implies a turning point at Imbalance =
0.48.
Below this threshold, more imbalance reduces LP EV; above it, the effect reverses.
Since JLP pools typically operate well above this point (SOL mean imbalance =
0.75, WBTC = 0.64),
the net marginal effect of imbalance at JLP's actual operating range is close to zero
or slightly positive. **Imbalance is not the enemy at the levels JLP actually operates.**

### 7.2 Regime Effects

Fear regime coefficient: +34.7320 bps (p = 0.0017)
Greed regime coefficient: -18.9302 bps (p = 0.0385)

Fear regimes (F&G < 30) tend to increase LP EV — panicked traders are more likely to get liquidated and close at losses, while their fees still flow to the pool. Greed regimes can erode LP EV as confident leveraged traders are more likely to close in profit. Neutral is the reference.

### 7.3 Volatility

Volatility coefficient: -58.7325 bps per unit of annualized vol
(t = -1.96, p = 0.0501)

Volatility has a negative association with LP EV, suggesting that volatile periods generate larger payouts to winning traders.

### 7.4 Liquidation Intensity

Liquidation/OI coefficient: +520.6561 bps (t = 5.41, p = 0.0000)

A higher share of OI getting liquidated on a given day is associated with higher LP EV, as expected — liquidations are pure LP gains.

### 7.5 Imbalance × Regime Interaction (Model 2)

Model 2 tests whether imbalance is *especially* harmful (or beneficial) under extreme sentiment:

- Imbalance x Greed: -49.6662 (p = 0.2477)
- Imbalance x Fear: -78.2697 (p = 0.0887)

Neither interaction is significant, meaning imbalance is not differentially harmful in greedy or fearful markets versus neutral sentiment. The pool's long bias does not become a bigger problem when market sentiment is extreme.

---

## 8. Conclusion

**Pool imbalance has a statistically measurable effect on LP EV, but the relationship is U-shaped.** The linear imbalance term is negative while the quadratic term is positive, meaning that at the high imbalance levels where JLP actually operates, the net effect is negligible or slightly positive. The main drivers of LP profitability are:

1. **Fees and liquidations dominate.** LP PnL is primarily driven by fee income and
   liquidation proceeds, both of which scale with OI and volatility regardless of
   directional skew.

2. **Sentiment regime matters more than balance.** Fear regimes (F&G < 30) are
   particularly favorable for LPs (panicked, overleveraged traders get liquidated),
   while greed regimes can erode EV as confident traders close positions profitably.
   This regime effect is independent of pool imbalance.

3. **Volatility is a double-edged sword.** The raw correlation between volatility and
   LP EV is positive (r = 0.09), but the regression
   coefficient is negative once liquidation intensity is controlled for. This
   "suppression effect" means volatility's benefit to LPs is channeled primarily
   through liquidations; holding liquidations constant, pure price swings hurt the LP
   (winning traders cash out larger gains).

4. **GMX's assumption may be overly conservative.** Penalising imbalance through
   funding adjustments reduces capital efficiency without clear evidence that
   imbalance itself harms LP returns. JLP's approach — tolerating imbalance while
   collecting fees — appears empirically justified over the observed period.

**Caveat:** This analysis uses aggregate market-day data (not individual position
outcomes). The OI denominator is a snapshot (not time-weighted average), which adds
noise. Results are conditional on the observed ~1-year sample and may not generalize
to extreme tail events or different market structures.

---

*Generated 2026-02-20 14:32 by ev_per_oi_analysis.py*
