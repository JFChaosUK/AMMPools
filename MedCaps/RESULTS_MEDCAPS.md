# Mid-Cap GMX GM Pools: Collective LP EV Analysis

## 1. Objective

Collective analysis of 7 mid-cap GMX perpetual markets (AAVE, ARB, DOGE, GMX, HYPE,
TAO, XRP) using the same EV-per-dollar-OI framework as the large-cap analyses.

---

## 2. Data

| Source | Description |
|--------|-------------|
| `GMXChartPoints_original.json` | 11722 hourly snapshots (all markets) |
| `GMX_*_gross_realized_pnl.csv` | Daily cumulative trader PnL per market |
| `MidCapLiquidations.json` + `AAVELiquidations.json` | 23388 liquidation events |
| `fear_greed.csv` | Crypto Fear & Greed Index |

**Panel:** 1718 observations, 7 markets, 246 days.
No volatility control (per-asset price series unavailable).

---

## 3. Descriptive Statistics

### EV and Imbalance by Market

| Market | Mean EV (bps) | Std | N | Mean Imbalance | Std Imb |
|--------|-------------|-----|---|----------------|---------|
| AAVE | -13.09 | 196.25 | 246 | 0.050 | 0.135 |
| ARB | 7.85 | 260.76 | 246 | 0.054 | 0.144 |
| DOGE | 8.75 | 176.25 | 246 | 0.010 | 0.124 |
| GMX | -9.70 | 263.20 | 242 | 0.114 | 0.152 |
| HYPE | 3.44 | 193.17 | 246 | 0.024 | 0.086 |
| TAO | -10.68 | 216.03 | 246 | 0.025 | 0.127 |
| XRP | -4.16 | 230.87 | 246 | 0.018 | 0.104 |


### EV by Regime

| Regime | Mean (bps) | Std | N |
|--------|-----------|-----|---|
| Fear | -17.59 | 261.01 | 752 |
| Neutral | 2.32 | 127.19 | 553 |
| Greed | 18.54 | 239.83 | 413 |

---

## 4. Charts

![EV Time Series](ev_timeseries.png)
![F&G Index](fng_timeseries.png)
![EV by Regime](ev_by_regime_box.png)
![EV by Regime Bar](ev_by_regime_bar.png)
![EV by Regime x Market](ev_by_regime_market.png)
![Imbalance vs EV](imbalance_vs_ev.png)
![Imbalance Time Series](imbalance_timeseries.png)
![Liq vs EV](liq_vs_ev.png)
![Correlations](correlation_heatmap.png)

---

## 5. Regression

### Model 1 — Main Effects (HAC SE, 7 lags)

| Variable | Coeff (bps) | Std Err | t-stat | p-value | Sig |
|----------|------------|---------|--------|---------|-----|
| Intercept | -32.7789 | 34.1257 | -0.96 | 0.3368 |  |
| Imbalance | -158.9060 | 91.8736 | -1.73 | 0.0837 |  |
| Imbalance² | -56.5518 | 259.3592 | -0.22 | 0.8274 |  |
| Greed regime | +5.1021 | 12.8334 | 0.40 | 0.6910 |  |
| Fear regime | -7.3669 | 13.5968 | -0.54 | 0.5879 |  |
| Liquidations / OI | +1528.7936 | 329.7416 | 4.64 | 0.0000 | *** |
| Avg leverage | +6.3489 | 6.3933 | 0.99 | 0.3207 |  |
| Turnover | -12.0779 | 7.4285 | -1.63 | 0.1040 |  |
| Market: ARB | +18.0833 | 19.0249 | 0.95 | 0.3419 |  |
| Market: DOGE | +14.8350 | 18.2699 | 0.81 | 0.4168 |  |
| Market: GMX | +11.7150 | 19.7924 | 0.59 | 0.5539 |  |
| Market: HYPE | +2.2455 | 17.2804 | 0.13 | 0.8966 |  |
| Market: TAO | -11.0204 | 18.3629 | -0.60 | 0.5484 |  |
| Market: XRP | -18.1621 | 32.9505 | -0.55 | 0.5815 |  |

R² = 0.1008, Adj R² = 0.0939, N = 1718

### Model 2 — Imbalance x Regime Interactions

| Variable | Coeff (bps) | Std Err | t-stat | p-value | Sig |
|----------|------------|---------|--------|---------|-----|
| Intercept | -31.2559 | 33.4017 | -0.94 | 0.3494 |  |
| Imbalance | -201.9352 | 76.4314 | -2.64 | 0.0082 | ** |
| Imbalance² | -55.7406 | 245.4839 | -0.23 | 0.8204 |  |
| Greed regime | +3.0587 | 15.2244 | 0.20 | 0.8408 |  |
| Fear regime | -9.0250 | 14.3531 | -0.63 | 0.5295 |  |
| Liquidations / OI | +1531.9650 | 340.9145 | 4.49 | 0.0000 | *** |
| Avg leverage | +6.3206 | 6.1889 | 1.02 | 0.3071 |  |
| Turnover | -12.1039 | 7.4401 | -1.63 | 0.1038 |  |
| Market: ARB | +18.0624 | 18.9487 | 0.95 | 0.3405 |  |
| Market: DOGE | +15.0526 | 18.0159 | 0.84 | 0.4034 |  |
| Market: GMX | +11.9247 | 19.8681 | 0.60 | 0.5484 |  |
| Market: HYPE | +2.3053 | 16.7748 | 0.14 | 0.8907 |  |
| Market: TAO | -11.4877 | 18.0831 | -0.64 | 0.5253 |  |
| Market: XRP | -18.6101 | 32.3068 | -0.58 | 0.5646 |  |
| Imbalance x Greed | +70.8483 | 330.0264 | 0.21 | 0.8300 |  |
| Imbalance x Fear | +48.5686 | 112.3548 | 0.43 | 0.6655 |  |

R² = 0.1009, Adj R² = 0.0930, N = 1718

---

## 6. Key Findings

- **Imbalance linear:** -158.91 bps (p = 0.0837) — not significant
- **Imbalance²:** -56.55 bps (p = 0.8274) — not significant
- **Liq/OI:** +1528.79 bps (p = 0.0000)
- **Imbalance-EV correlation:** -0.118

Same pattern as large-cap analysis: liquidations dominate LP returns, imbalance is a non-factor.

---

*Generated 2026-02-18 14:52 by medcap_ev_analysis.py*
