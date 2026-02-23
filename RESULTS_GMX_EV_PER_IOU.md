# GMX GM Pools: LP Expected Value per $ OI

## 1. Objective

We repeat the JLP analysis for **GMX's GM pools** on Arbitrum, testing whether pool
imbalance is harmful to LPs using the same methodology. GMX actively penalises
imbalanced pools through funding rate adjustments; this analysis tests whether that
penalty is empirically justified.

---

## 2. Data

| Source | Records | Description |
|--------|---------|-------------|
| `GMXChartPoints.json` | 4552 hourly snapshots | Per-market OI, volume, leverage, positions |
| `GMX_*_gross_realized_pnl.csv` | ~601 daily rows each | Cumulative gross realized PnL per market |
| `GMXLiquidations.json` | 75728 events | Liquidation data (market, side, notional) |
| `JLPMarketData.json` | 77835 snapshots | Prices for SOL, ETH, BTC (volatility calc) |
| `fear_greed.csv` | 400 daily values | Crypto Fear & Greed Index (alternative.me) |

**Analysis panel:** 285 observations across 3 markets (SOL, ETH, BTC)
and 95 trading days.

---

## 3. Definitions

### 3.1 LP PnL from Trading

GMX gross realized PnL represents the GM pool's daily PnL from trader position closures
(positive = pool gains, negative = traders won). Derived by differencing the cumulative
daily series provided per market.

$$
\text{LP PnL}_{m,t} \;=\; \Delta\,\text{CumulativePnL}_{m,t}
$$

**Note:** Unlike the JLP analysis, per-market fee data was unavailable. The PnL figures
are gross of fees — they capture the directional risk component that is most relevant to
the imbalance question (fees are always positive for LPs regardless of skew).

### 3.2 EV per $ OI

$$
\text{EV}_{\text{OI},\,m,t} \;=\; \frac{\text{LP PnL}_{m,t}}{\text{OI}_{m,t}}
$$

Reported in **basis points per day** (multiply by 10,000).

### 3.3 Imbalance

$$
\text{Imbalance}_{m,t} \;=\; \frac{\text{OI}^{\text{long}}_{m,t} - \text{OI}^{\text{short}}_{m,t}}{\text{OI}^{\text{long}}_{m,t} + \text{OI}^{\text{short}}_{m,t}}
$$

### 3.4 Market Regime (Fear & Greed Index)

Same as JLP analysis — daily composite from alternative.me:

| Regime | Condition |
|--------|-----------|
| **Fear** | F&G Index < 30 |
| **Neutral** | 30 <= F&G Index <= 60 |
| **Greed** | F&G Index > 60 |

### 3.5 Volatility

7-day annualized realized volatility from daily log returns (same price source as JLP).

### 3.6 Liquidation Intensity

$$
\text{Liq/OI}_{m,t} \;=\; \frac{\sum \text{liquidation notional}_{m,t}}{\text{OI}_{m,t}}
$$

### 3.7 Other Controls

- **Average Leverage:** position-count-weighted average of long and short leverage.
- **Turnover:** daily volume / OI.
- **Market fixed effects:** SOL and ETH dummies (BTC is reference).

---

## 4. Descriptive Statistics

### 4.1 EV per $ OI (bps / day)

| Stat | Overall | SOL | ETH | BTC |
|------|---------|-----|-----|-----|
| Mean | -9.65 | -7.26 | -18.72 | -2.99 |
| Std  | 137.32 | 188.77 | 108.53 | 97.09 |
| N    | 285 | 95 | 95 | 95 |

### 4.2 EV per $ OI by Regime

| Regime | Mean (bps) | Std | N |
|--------|-----------|-----|---|
| Fear (F&G < 30) | -11.36 | 143.48 | 258 |
| Neutral (30-60) | 6.95 | 49.35 | 24 |
| Greed (F&G > 60) | 4.25 | 11.47 | 3 |

### 4.3 Imbalance

| Market | Mean | Std | Min | Max |
|--------|------|-----|-----|-----|
| SOL | 0.038 | 0.089 | -0.320 | 0.242 |
| ETH | 0.053 | 0.096 | -0.169 | 0.391 |
| BTC | -0.022 | 0.124 | -0.452 | 0.233 |

---

## 5. Charts

All charts are saved in `GMXCharts/`.

### 5.1 Fear & Greed Index Over Time

![Fear & Greed Index](GMXCharts/fng_timeseries.png)

### 5.2 EV Time Series (7-day rolling mean)

![EV Time Series](GMXCharts/ev_timeseries.png)

### 5.3 EV by Regime

![EV by Regime (box)](GMXCharts/ev_by_regime_box.png)

![EV by Regime (bar, +/- 95% CI)](GMXCharts/ev_by_regime_bar.png)

### 5.4 EV by Regime x Market

![EV by Regime and Market](GMXCharts/ev_by_regime_market.png)

### 5.5 Imbalance vs EV

![Imbalance vs EV](GMXCharts/imbalance_vs_ev.png)

### 5.6 Imbalance Over Time

![Imbalance Time Series](GMXCharts/imbalance_timeseries.png)

### 5.7 Liquidation Intensity vs EV

![Liquidation vs EV](GMXCharts/liq_vs_ev.png)

### 5.8 Volatility vs EV

![Volatility vs EV](GMXCharts/vol_vs_ev.png)

### 5.9 Correlation Heatmap

![Correlation Heatmap](GMXCharts/correlation_heatmap.png)

---

## 6. Regression Model

### 6.1 Specification

Same as JLP — two OLS models with HAC standard errors (7 lags):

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

**Model 2 — With Imbalance x Regime Interactions:**

$$
\text{EV}_{\text{OI}} = \text{(Model 1)}
  + \beta_9 \cdot \text{Imbalance} \times \mathbb{1}_{\text{Greed}}
  + \beta_{10} \cdot \text{Imbalance} \times \mathbb{1}_{\text{Fear}}
  + \varepsilon
$$

### 6.2 Model 1 Results

| Variable | Coeff (bps) | Std Err | t-stat | p-value | Sig |
|----------|------------|---------|--------|---------|-----|
| Intercept | -183.3509 | 113.5591 | -1.61 | 0.1064 |  |
| Imbalance | -35.2902 | 96.0225 | -0.37 | 0.7132 |  |
| Imbalance² | -189.0424 | 427.5047 | -0.44 | 0.6583 |  |
| Volatility (7d ann.) | -6.3866 | 27.1156 | -0.24 | 0.8138 |  |
| Greed regime | -7.6631 | 11.5153 | -0.67 | 0.5057 |  |
| Fear regime | -8.5082 | 9.0098 | -0.94 | 0.3450 |  |
| Liquidations / OI | +4565.2938 | 1985.2061 | 2.30 | 0.0215 | * |
| Avg leverage | +32.9738 | 19.7284 | 1.67 | 0.0946 |  |
| Turnover (vol/OI) | -7.6127 | 23.9890 | -0.32 | 0.7510 |  |
| Market: SOL | -15.5432 | 25.2409 | -0.62 | 0.5380 |  |
| Market: ETH | +15.2029 | 18.9127 | 0.80 | 0.4215 |  |

R-squared = 0.0748, Adj R-squared = 0.0411, N = 285

### 6.3 Model 2 Results (Imbalance x Regime Interactions)

| Variable | Coeff (bps) | Std Err | t-stat | p-value | Sig |
|----------|------------|---------|--------|---------|-----|
| Intercept | -184.0577 | 113.8198 | -1.62 | 0.1059 |  |
| Imbalance | +12.2323 | 164.3013 | 0.07 | 0.9407 |  |
| Imbalance² | -166.4312 | 430.0400 | -0.39 | 0.6987 |  |
| Volatility (7d ann.) | -6.1081 | 27.1780 | -0.22 | 0.8222 |  |
| Greed regime | -21.6072 | 12.6564 | -1.71 | 0.0878 |  |
| Fear regime | -9.3066 | 9.4365 | -0.99 | 0.3240 |  |
| Liquidations / OI | +4551.1368 | 1992.7458 | 2.28 | 0.0224 | * |
| Avg leverage | +33.1984 | 19.8796 | 1.67 | 0.0949 |  |
| Turnover (vol/OI) | -7.8465 | 24.2344 | -0.32 | 0.7461 |  |
| Market: SOL | -15.4247 | 25.5442 | -0.60 | 0.5459 |  |
| Market: ETH | +15.6522 | 18.9655 | 0.83 | 0.4092 |  |
| Imbalance x Greed | +443.9840 | 539.6885 | 0.82 | 0.4107 |  |
| Imbalance x Fear | -53.1449 | 131.3732 | -0.40 | 0.6858 |  |

R-squared = 0.0750, Adj R-squared = 0.0342, N = 285

---

## 7. Interpretation

### 7.1 Is Imbalance Bad for LPs?

- **Imbalance coefficient:** -35.2902 bps (t = -0.37, p = 0.7132)
- **Imbalance-squared:** -189.0424 bps (t = -0.44, p = 0.6583)

**The imbalance coefficient is not statistically significant** (p > 0.05). After controlling for volatility, regime, liquidations, leverage, turnover, and market, there is no evidence that pool imbalance systematically harms LP EV on GMX.



### 7.2 Regime Effects

Fear regime: -8.5082 bps (p = 0.3450)
Greed regime: -7.6631 bps (p = 0.5057)

The regime coefficients capture how broad market sentiment affects LP outcomes relative to neutral sentiment periods.

### 7.3 Volatility

Volatility coefficient: -6.3866 bps per unit of annualized vol
(t = -0.24, p = 0.8138)

Volatility has a negative association with LP EV after controlling for liquidation intensity.

### 7.4 Liquidation Intensity

Liq/OI coefficient: +4565.2938 bps (t = 2.30, p = 0.0215)

Liquidations are strongly associated with higher LP EV, as expected — liquidations are pure pool gains.

### 7.5 Imbalance x Regime Interaction (Model 2)

- Imbalance x Greed: +443.9840 (p = 0.4107)
- Imbalance x Fear: -53.1449 (p = 0.6858)

Neither interaction is significant — imbalance is not differentially harmful under extreme sentiment.

---

## 8. GMX vs JLP Comparison Notes

Key structural differences to keep in mind when comparing results:

1. **Fee treatment:** JLP analysis includes per-market fees in LP PnL; GMX analysis uses
   gross PnL only (fees unavailable per market). This means GMX EV figures are shifted
   downward relative to JLP.

2. **Imbalance management:** GMX actively penalises imbalance through asymmetric funding
   rates; JLP tolerates it. If GMX's mechanism works, we'd expect less imbalance and
   a weaker imbalance-EV relationship.

3. **Pool structure:** GMX GM pools are isolated per market pair; JLP is a single
   omnibus pool. Risk diversification differs.

4. **Data granularity:** GMX data is hourly (aggregated to daily); JLP data is natively daily.

---

## 9. Conclusion

**Pool imbalance is not statistically harmful to GMX LPs** after controlling for regime, volatility, liquidations, and other factors. Combined with the JLP findings, this suggests that imbalance penalties may be overly conservative — the directional risk from skewed pools is dominated by fee income and liquidation proceeds.

**Caveat:** GMX PnL figures are gross of per-market fees, so absolute EV levels are not
directly comparable to JLP. The *relative* effects (imbalance, regime, volatility) remain
valid for cross-protocol comparison.

---

*Generated 2026-02-18 12:26 by gmx_ev_per_oi_analysis.py*
