"""
Single-market analysis: GMX AAVE GM pool.
No volatility control (no price data), no liquidations (zero events).
"""
import json, os, warnings
from datetime import datetime

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd
import seaborn as sns
import statsmodels.api as sm

warnings.filterwarnings("ignore", category=FutureWarning)
warnings.filterwarnings("ignore", category=UserWarning)

BASE = "/Users/zk50/AMMPools"
GMX_ORIG = os.path.join(BASE, "GMXChartPoints_original.json")
PNL_CSV = os.path.join(BASE, "GMX_AAVE_gross_realized_pnl.csv")
AAVE_LIQ = os.path.join(BASE, "AAVELiquidations.json")
FNG_CSV = os.path.join(BASE, "fear_greed.csv")
CHARTS = os.path.join(BASE, "AAVECharts")
os.makedirs(CHARTS, exist_ok=True)

AAVE_MID = "0x1cbba6346f110c8a5ea739ef2d1eb182990e4eb2"

# Style
BG = "#FAFAFA"
GRID_CLR = "#E0E0E0"
TEXT_CLR = "#2D3436"
ACCENT_GRAY = "#B2BEC3"
C_AAVE = "#B6509E"
C_FEAR = "#D63031"
C_NEUTRAL = "#636E72"
C_GREED = "#00B894"
REGIME_COLORS = {"Fear": C_FEAR, "Neutral": C_NEUTRAL, "Greed": C_GREED}
REGIME_PAL = [C_FEAR, C_NEUTRAL, C_GREED]
REGIME_ORDER = ["Fear", "Neutral", "Greed"]

plt.rcParams.update({
    "figure.facecolor": BG, "axes.facecolor": BG, "savefig.facecolor": BG,
    "axes.edgecolor": GRID_CLR, "axes.grid": True, "grid.color": GRID_CLR,
    "grid.linewidth": 0.5, "grid.alpha": 0.7, "axes.linewidth": 0.8,
    "axes.spines.top": False, "axes.spines.right": False,
    "text.color": TEXT_CLR, "axes.labelcolor": TEXT_CLR,
    "xtick.color": TEXT_CLR, "ytick.color": TEXT_CLR,
    "font.family": "sans-serif", "font.size": 11,
    "axes.titlesize": 15, "axes.labelsize": 12,
    "legend.framealpha": 0.9, "legend.edgecolor": GRID_CLR,
})

# ===================================================================
print("=" * 60)
print("1. LOADING DATA")
print("=" * 60)

print("  Loading GMXChartPoints_original.json ...")
with open(GMX_ORIG, "r") as f:
    raw = f.read().rstrip()
if not raw.endswith("]"):
    raw = raw.rstrip(",") + "\n]"
gmx_raw = json.loads(raw)
del raw
print(f"    {len(gmx_raw)} records")

print("  Loading AAVE PnL CSV ...")
pnl = pd.read_csv(PNL_CSV)
pnl["date"] = pd.to_datetime(pnl["Timestamp"], unit="ms").dt.normalize()
pnl = pnl.sort_values("date").reset_index(drop=True)
pnl["daily_pnl"] = pnl["Aggregated"].diff()
print(f"    {len(pnl)} days, {pnl['date'].min().date()} -> {pnl['date'].max().date()}")

print("  Loading AAVE Liquidations ...")
with open(AAVE_LIQ, "r") as f:
    aave_liqs = json.load(f)
print(f"    {len(aave_liqs)} events")

print("  Loading Fear & Greed Index ...")
fng = pd.read_csv(FNG_CSV, parse_dates=["date"]).sort_values("date").reset_index(drop=True)

# ===================================================================
print("\n" + "=" * 60)
print("2. BUILDING DAILY PANEL")
print("=" * 60)

rows = []
for rec in gmx_raw:
    ts_str = rec.get("timestamp", {}).get("$date", "")[:10]
    if not ts_str:
        continue
    ts = pd.Timestamp(ts_str)
    hour_str = rec.get("timestamp", {}).get("$date", "")[11:13]
    hour = int(hour_str) if hour_str else 0

    for m in rec.get("markets", []):
        if m.get("marketId") != AAVE_MID:
            continue
        short_met = m.get("shortPositionsMetrics", {})
        long_met = m.get("longPositionsMetrics", {})
        rows.append({
            "date": ts, "hour": hour,
            "long_oi": m.get("longOpenInterest", 0),
            "short_oi": m.get("shortOpenInterest", 0),
            "daily_volume": m.get("dailyVolumeUsd", 0),
            "open_positions": m.get("openPositions", 0),
            "long_count": long_met.get("positionsCount", 0),
            "short_count": short_met.get("positionsCount", 0),
            "long_avg_lev": long_met.get("averageLeverage", 0),
            "short_avg_lev": short_met.get("averageLeverage", 0),
        })

hourly = pd.DataFrame(rows)
print(f"  Hourly rows: {len(hourly)}")

hourly = hourly.sort_values(["date", "hour"])
eod = hourly.groupby("date").last().reset_index()
vol_max = hourly.groupby("date")["daily_volume"].max().reset_index()
vol_max.rename(columns={"daily_volume": "dv_max"}, inplace=True)
panel = eod.merge(vol_max, on="date", how="left")
panel["daily_volume"] = panel["dv_max"]
panel.drop(columns=["dv_max", "hour"], inplace=True)

panel["total_oi"] = panel["long_oi"] + panel["short_oi"]
panel["imbalance"] = np.where(
    panel["total_oi"] > 0,
    (panel["long_oi"] - panel["short_oi"]) / panel["total_oi"], np.nan)

total_pos = panel["long_count"] + panel["short_count"]
panel["avg_leverage"] = np.where(
    total_pos > 0,
    (panel["long_avg_lev"] * panel["long_count"] +
     panel["short_avg_lev"] * panel["short_count"]) / total_pos, np.nan)

panel["turnover"] = np.where(
    panel["total_oi"] > 0, panel["daily_volume"] / panel["total_oi"], np.nan)

print(f"  Daily panel: {len(panel)} rows")
print(f"  Date range : {panel['date'].min().date()} -> {panel['date'].max().date()}")

# ===================================================================
print("\n" + "=" * 60)
print("3. MERGING PNL & REGIME")
print("=" * 60)

pnl_merge = pnl[pnl["daily_pnl"].notna()][["date", "daily_pnl"]].copy()
panel = panel.merge(pnl_merge, on="date", how="left")
# Negative in CSV = trader loss = LP gain
panel["lp_pnl"] = -panel["daily_pnl"]
panel["ev_per_oi"] = np.where(
    panel["total_oi"] > 0, panel["lp_pnl"] / panel["total_oi"], np.nan)
panel["ev_bps"] = panel["ev_per_oi"] * 10_000

panel = panel.merge(fng[["date", "fng_value", "fng_class"]], on="date", how="left")


def fng_regime(v):
    if pd.isna(v): return np.nan
    if v < 30: return "Fear"
    elif v > 60: return "Greed"
    return "Neutral"


panel["regime"] = panel["fng_value"].apply(fng_regime)

# Aggregate liquidations
liq_rows = []
for rec in aave_liqs:
    ts = rec.get("timestamp")
    amt = rec.get("amountUSD", 0)
    if ts and amt:
        dt = pd.Timestamp(ts, unit="ms").normalize()
        liq_rows.append({"date": dt, "liq_usd": amt})

if liq_rows:
    liq_df = pd.DataFrame(liq_rows)
    daily_liq = liq_df.groupby("date").agg(
        liq_count=("liq_usd", "count"), liq_notional=("liq_usd", "sum")).reset_index()
    panel = panel.merge(daily_liq, on="date", how="left")
else:
    panel["liq_count"] = 0
    panel["liq_notional"] = 0.0

panel["liq_count"] = panel["liq_count"].fillna(0)
panel["liq_notional"] = panel["liq_notional"].fillna(0)
panel["liq_per_oi"] = np.where(
    panel["total_oi"] > 0, panel["liq_notional"] / panel["total_oi"], np.nan)
print(f"  Liquidation days with events: {(panel['liq_count'] > 0).sum()}")

analysis = panel.dropna(subset=["ev_per_oi", "imbalance", "regime"]).copy().reset_index(drop=True)
n_obs = len(analysis)
n_days = analysis["date"].nunique()

print(f"  Analysis rows : {n_obs}")
print(f"  Date range    : {analysis['date'].min().date()} -> {analysis['date'].max().date()}")
print(f"  Mean LP PnL   : ${analysis['lp_pnl'].mean():,.0f}/day")
print(f"  Regime counts :\n{analysis['regime'].value_counts().to_string()}")

# ===================================================================
print("\n" + "=" * 60)
print("4. DESCRIPTIVE STATISTICS")
print("=" * 60)

desc = analysis["ev_bps"].describe()
desc_regime = analysis.groupby("regime")["ev_bps"].agg(["mean", "std", "count"]).reindex(REGIME_ORDER)
desc_imb = analysis["imbalance"].describe()

print(f"\n--- EV (bps/day) ---\n{desc.to_string()}")
print(f"\n--- EV by Regime ---\n{desc_regime.to_string()}")
print(f"\n--- Imbalance ---\n{desc_imb.to_string()}")

ev_mean = analysis["ev_bps"].mean()
ev_std = analysis["ev_bps"].std()
imb_mean = analysis["imbalance"].mean()

corr_cols = ["ev_bps", "imbalance", "liq_per_oi", "avg_leverage", "turnover"]
corr_mat = analysis[corr_cols].corr()
print(f"\n--- Correlations ---\n{corr_mat.round(3).to_string()}")

# ===================================================================
print("\n" + "=" * 60)
print("5. CHARTS")
print("=" * 60)


def savefig(fig, name):
    fig.savefig(os.path.join(CHARTS, name), dpi=200, bbox_inches="tight", facecolor=BG)
    plt.close(fig)
    print(f"  Saved {name}")


# EV time series
fig, ax = plt.subplots(figsize=(13, 5.5))
sub = analysis.sort_values("date")
roll = sub.set_index("date")["ev_bps"].rolling(7, min_periods=3).mean()
ax.plot(roll.index, roll.values, color=C_AAVE, linewidth=2.2, alpha=0.9)
ax.axhline(0, color=ACCENT_GRAY, ls="--", lw=1, alpha=0.7)
ax.set_ylabel("EV per $ OI (bps / day)")
ax.set_title("AAVE GM Pool: LP EV per $ OI (7-day rolling mean)", fontweight="bold", pad=10)
ax.yaxis.set_major_formatter(mticker.FormatStrFormatter("%.1f"))
fig.tight_layout()
savefig(fig, "ev_timeseries.png")

# EV by regime box
fig, ax = plt.subplots(figsize=(8, 5.5))
sns.boxplot(data=analysis, x="regime", y="ev_bps", order=REGIME_ORDER,
            palette=REGIME_COLORS, showfliers=False, ax=ax,
            linewidth=1.2, width=0.55,
            boxprops=dict(alpha=0.85), medianprops=dict(color=TEXT_CLR, lw=2))
ax.axhline(0, color=ACCENT_GRAY, ls="--", lw=1, alpha=0.7)
ax.set_ylabel("EV per $ OI (bps / day)")
ax.set_xlabel("Fear & Greed Regime")
ax.set_title("AAVE: EV per $ OI by Regime", fontweight="bold", pad=10)
fig.tight_layout()
savefig(fig, "ev_by_regime_box.png")

# EV by regime bar
regime_means = analysis.groupby("regime")["ev_bps"].mean().reindex(REGIME_ORDER)
regime_se = analysis.groupby("regime")["ev_bps"].sem().reindex(REGIME_ORDER)
fig, ax = plt.subplots(figsize=(7.5, 5.5))
bars = ax.bar(REGIME_ORDER, regime_means, yerr=regime_se * 1.96,
              color=REGIME_PAL, capsize=6, edgecolor="white", linewidth=1.5,
              width=0.55, error_kw=dict(lw=1.5, capthick=1.5, color=TEXT_CLR))
ax.axhline(0, color=ACCENT_GRAY, ls="--", lw=1, alpha=0.7)
ax.set_ylabel("Mean EV per $ OI (bps / day)")
ax.set_xlabel("Fear & Greed Regime")
ax.set_title("AAVE: Mean LP EV by Regime (+/- 95% CI)", fontweight="bold", pad=10)
for bar, val in zip(bars, regime_means):
    ypos = max(bar.get_height(), 0) + regime_se.max() * 2.5
    ax.text(bar.get_x() + bar.get_width() / 2, ypos,
            f"{val:.1f}", ha="center", va="bottom", fontsize=12, fontweight="bold",
            color=TEXT_CLR)
fig.tight_layout()
savefig(fig, "ev_by_regime_bar.png")

# Imbalance vs EV scatter
fig, ax = plt.subplots(figsize=(9, 5.5))
ax.scatter(analysis["imbalance"], analysis["ev_bps"], alpha=0.4, s=24,
           color=C_AAVE, edgecolors="white", linewidths=0.3)
z = np.polyfit(analysis["imbalance"].dropna(),
               analysis.loc[analysis["imbalance"].notna(), "ev_bps"], 2)
xr = np.linspace(analysis["imbalance"].min(), analysis["imbalance"].max(), 100)
ax.plot(xr, np.polyval(z, xr), color=TEXT_CLR, lw=2, alpha=0.8)
ax.axhline(0, color=ACCENT_GRAY, ls="--", lw=0.8, alpha=0.6)
ax.set_xlabel("Imbalance (long-short / total)")
ax.set_ylabel("EV per $ OI (bps / day)")
ax.set_title("AAVE: Imbalance vs LP Expected Value", fontweight="bold", pad=10)
fig.tight_layout()
savefig(fig, "imbalance_vs_ev.png")

# Imbalance time series
fig, ax = plt.subplots(figsize=(13, 5.5))
ax.plot(sub["date"], sub["imbalance"], color=C_AAVE, linewidth=2, alpha=0.85)
ax.axhline(0, color=ACCENT_GRAY, ls=":", lw=1, alpha=0.5)
ax.set_ylabel("Imbalance (long-short / total)")
ax.set_title("AAVE: OI Imbalance Over Time", fontweight="bold", pad=10)
fig.tight_layout()
savefig(fig, "imbalance_timeseries.png")

# Correlation heatmap
fig, ax = plt.subplots(figsize=(7, 5.5))
mask_tri = np.triu(np.ones_like(corr_mat, dtype=bool), k=1)
cmap_heat = sns.diverging_palette(10, 150, s=80, l=55, as_cmap=True)
sns.heatmap(corr_mat, mask=mask_tri, annot=True, fmt=".2f", cmap=cmap_heat,
            center=0, vmin=-1, vmax=1, square=True, linewidths=1.2, ax=ax,
            linecolor=BG, annot_kws={"fontsize": 11, "fontweight": "bold"},
            xticklabels=["EV (bps)", "Imbalance", "Liq/OI", "Avg Lev", "Turnover"],
            yticklabels=["EV (bps)", "Imbalance", "Liq/OI", "Avg Lev", "Turnover"])
ax.set_title("AAVE: Correlation Matrix", fontweight="bold", pad=14)
fig.tight_layout()
savefig(fig, "correlation_heatmap.png")

# ===================================================================
print("\n" + "=" * 60)
print("6. REGRESSION")
print("=" * 60)

reg = analysis.copy()
reg["imbalance_sq"] = reg["imbalance"] ** 2
reg["regime_greed"] = (reg["regime"] == "Greed").astype(int)
reg["regime_fear"] = (reg["regime"] == "Fear").astype(int)

X1_cols = ["imbalance", "imbalance_sq", "regime_greed", "regime_fear",
           "liq_per_oi", "avg_leverage", "turnover"]
X1 = sm.add_constant(reg[X1_cols].astype(float))
y = reg["ev_bps"].astype(float)
valid = X1.notna().all(axis=1) & y.notna()
X1, y_clean = X1[valid], y[valid]

model1 = sm.OLS(y_clean, X1).fit(cov_type="HAC", cov_kwds={"maxlags": 7})
print(model1.summary())

imb_coef = model1.params["imbalance"]
imb_t = model1.tvalues["imbalance"]
imb_p = model1.pvalues["imbalance"]

# Model 2 with interactions
reg2 = reg.loc[valid].copy()
reg2["imb_x_greed"] = reg2["imbalance"] * reg2["regime_greed"]
reg2["imb_x_fear"] = reg2["imbalance"] * reg2["regime_fear"]
X2_cols = X1_cols + ["imb_x_greed", "imb_x_fear"]
X2 = sm.add_constant(reg2[X2_cols].astype(float))
y2 = reg2["ev_bps"].astype(float)
model2 = sm.OLS(y2, X2).fit(cov_type="HAC", cov_kwds={"maxlags": 7})


def coef_row(model, name, label=None):
    label = label or name
    c = model.params[name]
    se = model.bse[name]
    t = model.tvalues[name]
    p = model.pvalues[name]
    sig = "***" if p < 0.001 else "**" if p < 0.01 else "*" if p < 0.05 else ""
    return f"| {label} | {c:+.4f} | {se:.4f} | {t:.2f} | {p:.4f} | {sig} |"


m1_rows = [coef_row(model1, c, l) for c, l in [
    ("const", "Intercept"), ("imbalance", "Imbalance"),
    ("imbalance_sq", "Imbalance²"), ("regime_greed", "Greed regime"),
    ("regime_fear", "Fear regime"), ("liq_per_oi", "Liquidations / OI"),
    ("avg_leverage", "Avg leverage"), ("turnover", "Turnover (vol/OI)")]]

m2_rows = [coef_row(model2, c, l) for c, l in [
    ("const", "Intercept"), ("imbalance", "Imbalance"),
    ("imbalance_sq", "Imbalance²"), ("regime_greed", "Greed regime"),
    ("regime_fear", "Fear regime"), ("liq_per_oi", "Liquidations / OI"),
    ("avg_leverage", "Avg leverage"), ("turnover", "Turnover (vol/OI)"),
    ("imb_x_greed", "Imbalance x Greed"), ("imb_x_fear", "Imbalance x Fear")]]

# ===================================================================
print("\n" + "=" * 60)
print("7. WRITING MARKDOWN")
print("=" * 60)

md = f"""# AAVE GM Pool: LP Expected Value per $ OI

Single-market analysis of GMX's AAVE perpetual market.

## Data

- **GMXChartPoints** (hourly -> daily): {len(panel)} days of OI, volume, leverage
- **AAVE gross realized PnL CSV**: daily cumulative trader PnL
- **Fear & Greed Index**: regime classification
- **AAVELiquidations.json**: liquidation events
- **Volatility**: excluded (no AAVE price series available)

**Analysis panel:** {n_obs} observations over {n_days} days.

---

## Descriptive Statistics

| Stat | EV (bps/day) | Imbalance |
|------|-------------|-----------|
| Mean | {ev_mean:.2f} | {imb_mean:.3f} |
| Std | {ev_std:.2f} | {desc_imb['std']:.3f} |
| Min | {desc['min']:.2f} | {desc_imb['min']:.3f} |
| Median | {desc['50%']:.2f} | {desc_imb['50%']:.3f} |
| Max | {desc['max']:.2f} | {desc_imb['max']:.3f} |

### EV by Regime

| Regime | Mean (bps) | Std | N |
|--------|-----------|-----|---|
| Fear | {desc_regime.loc['Fear','mean']:.2f} | {desc_regime.loc['Fear','std']:.2f} | {int(desc_regime.loc['Fear','count'])} |
| Neutral | {desc_regime.loc['Neutral','mean']:.2f} | {desc_regime.loc['Neutral','std']:.2f} | {int(desc_regime.loc['Neutral','count'])} |
| Greed | {desc_regime.loc['Greed','mean']:.2f} | {desc_regime.loc['Greed','std']:.2f} | {int(desc_regime.loc['Greed','count'])} |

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
{chr(10).join(m1_rows)}

R² = {model1.rsquared:.4f}, Adj R² = {model1.rsquared_adj:.4f}, N = {int(model1.nobs)}

### Model 2 — Imbalance x Regime Interactions

| Variable | Coeff (bps) | Std Err | t-stat | p-value | Sig |
|----------|------------|---------|--------|---------|-----|
{chr(10).join(m2_rows)}

R² = {model2.rsquared:.4f}, Adj R² = {model2.rsquared_adj:.4f}, N = {int(model2.nobs)}

---

## Key Findings

- **Imbalance:** {imb_coef:+.2f} bps (p = {imb_p:.4f}) — {"not significant" if imb_p > 0.05 else "significant"}
- **Imbalance correlation with EV:** {corr_mat.loc['ev_bps','imbalance']:.3f}
- This is a tiny, illiquid market (~${analysis['total_oi'].mean():,.0f} avg OI) with zero
  liquidations. Results should be interpreted with extreme caution.

---

*Generated {datetime.now().strftime('%Y-%m-%d %H:%M')} by aave_ev_analysis.py*
"""

out = os.path.join(CHARTS, "RESULTS_AAVE.md")
with open(out, "w") as f:
    f.write(md)
print(f"  Saved {out}")

print("\n" + "=" * 60)
print("DONE.")
print("=" * 60)
