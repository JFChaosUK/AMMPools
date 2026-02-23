# AAVE GM Pool: LP Expected Value per $ OI

Single-market analysis of GMX's AAVE perpetual market.

## Data

- **GMXChartPoints** (hourly -> daily): 246 days of OI, volume, leverage
- **AAVE gross realized PnL CSV**: daily cumulative trader PnL
- **Fear & Greed Index**: regime classification
- **AAVELiquidations.json**: liquidation events
- **Volatility**: excluded (no AAVE price series available)

**Analysis panel:** 246 observations over 246 days.

---

## Descriptive Statistics

| Stat | EV (bps/day) | Imbalance |
|------|-------------|-----------|
| Mean | -13.09 | 0.050 |
| Std | 196.25 | 0.135 |
| Min | -1849.48 | -0.494 |
| Median | -5.16 | 0.054 |
| Max | 1073.42 | 0.722 |

### EV by Regime

| Regime | Mean (bps) | Std | N |
|--------|-----------|-----|---|
| Fear | -33.38 | 222.08 | 108 |
| Neutral | -8.24 | 180.33 | 79 |
| Greed | 17.54 | 161.90 | 59 |

---

## Charts

![EV Time Series](AAVECharts/ev_timeseries.png)
![EV by Regime](AAVECharts/ev_by_regime_box.png)
![EV by Regime Bar](AAVECharts/ev_by_regime_bar.png)
![Imbalance vs EV](AAVECharts/imbalance_vs_ev.png)
![Imbalance Over Time](AAVECharts/imbalance_timeseries.png)
![Correlations](AAVECharts/correlation_heatmap.png)

---

## Regression

Model without volatility or liquidation controls (unavailable for this market).

### Model 1 — Main Effects

| Variable | Coeff (bps) | Std Err | t-stat | p-value | Sig |
|----------|------------|---------|--------|---------|-----|
| Intercept | -134.3079 | 67.9192 | -1.98 | 0.0480 | * |
| Imbalance | -155.0300 | 108.5782 | -1.43 | 0.1533 |  |
| Imbalance² | +811.0524 | 255.2920 | 3.18 | 0.0015 | ** |
| Greed regime | +15.9301 | 25.1867 | 0.63 | 0.5271 |  |
| Fear regime | +11.8783 | 26.6351 | 0.45 | 0.6556 |  |
| Liquidations / OI | +4884.6493 | 748.2947 | 6.53 | 0.0000 | *** |
| Avg leverage | +25.8905 | 13.1522 | 1.97 | 0.0490 | * |
| Turnover (vol/OI) | -96.1696 | 45.7614 | -2.10 | 0.0356 | * |

R² = 0.2891, Adj R² = 0.2682, N = 246

### Model 2 — Imbalance x Regime Interactions

| Variable | Coeff (bps) | Std Err | t-stat | p-value | Sig |
|----------|------------|---------|--------|---------|-----|
| Intercept | -137.4373 | 68.7534 | -2.00 | 0.0456 | * |
| Imbalance | -329.1784 | 157.9942 | -2.08 | 0.0372 | * |
| Imbalance² | +794.8833 | 248.6871 | 3.20 | 0.0014 | ** |
| Greed regime | -2.4401 | 28.7285 | -0.08 | 0.9323 |  |
| Fear regime | +7.1933 | 30.4204 | 0.24 | 0.8131 |  |
| Liquidations / OI | +5340.1745 | 766.5179 | 6.97 | 0.0000 | *** |
| Avg leverage | +27.8773 | 13.8342 | 2.02 | 0.0439 | * |
| Turnover (vol/OI) | -99.4936 | 43.2073 | -2.30 | 0.0213 | * |
| Imbalance x Greed | +504.7256 | 332.0167 | 1.52 | 0.1285 |  |
| Imbalance x Fear | +180.4241 | 181.5354 | 0.99 | 0.3203 |  |

R² = 0.2974, Adj R² = 0.2706, N = 246

---

## Key Findings

- **Imbalance:** -155.03 bps (p = 0.1533) — not significant
- **Imbalance correlation with EV:** -0.100
- This is a tiny, illiquid market (~$738,798 avg OI) with zero
  liquidations. Results should be interpreted with extreme caution.

---

*Generated 2026-02-18 12:44 by aave_ev_analysis.py*
