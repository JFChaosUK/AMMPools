"""
Mid-cap GMX GM pools collective analysis: AAVE, ARB, DOGE, GMX, HYPE, TAO, XRP.
No volatility control (no price data). Liquidations from MidCapLiquidations.json +
AAVELiquidations.json.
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
FNG_CSV = os.path.join(BASE, "fear_greed.csv")
CHARTS = os.path.join(BASE, "MedCaps")
os.makedirs(CHARTS, exist_ok=True)

MARKETS = {
    "0x1cbba6346f110c8a5ea739ef2d1eb182990e4eb2": "AAVE",
    "0xc25cef6061cf5de5eb761b50e4743c1f5d7e5407": "ARB",
    "0x6853ea96ff216fab11d2d930ce3c508556a4bdc4": "DOGE",
    "0x55391d178ce46e7ac8eaaea50a72d1a5a8a622da": "GMX",
    "0xbcb8fe13d02b023e8f94f6881cc0192fd918a5c0": "HYPE",
    "0xe55e1a29985488a2c8846a91e925c2b7c6564db1": "TAO",
    "0x0ccb4faa6f1f1b30911619f1184082ab4e25813c": "XRP",
}

PNL_CSVS = {mkt: os.path.join(BASE, f"GMX_{mkt}_gross_realized_pnl.csv")
            for mkt in MARKETS.values()}

LIQ_FILES = [
    os.path.join(BASE, "MidCapLiquidations.json"),
    os.path.join(BASE, "AAVELiquidations.json"),
]

# Style
BG = "#FAFAFA"
GRID_CLR = "#E0E0E0"
TEXT_CLR = "#2D3436"
ACCENT_GRAY = "#B2BEC3"
C_FEAR = "#D63031"
C_NEUTRAL = "#636E72"
C_GREED = "#00B894"
REGIME_COLORS = {"Fear": C_FEAR, "Neutral": C_NEUTRAL, "Greed": C_GREED}
REGIME_PAL = [C_FEAR, C_NEUTRAL, C_GREED]
REGIME_ORDER = ["Fear", "Neutral", "Greed"]

MKT_COLORS = {
    "AAVE": "#B6509E", "ARB": "#28A0F0", "DOGE": "#C2A633",
    "GMX": "#4D69FA", "HYPE": "#00D1B2", "TAO": "#FF6B6B", "XRP": "#23292F",
}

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

print("  Loading PnL CSVs ...")
pnl_dfs = {}
for mkt, path in PNL_CSVS.items():
    if not os.path.exists(path):
        print(f"    SKIP {mkt}: {path} not found")
        continue
    df = pd.read_csv(path)
    df["date"] = pd.to_datetime(df["Timestamp"], unit="ms").dt.normalize()
    df = df.sort_values("date").reset_index(drop=True)
    df["daily_pnl"] = df["Aggregated"].diff()
    pnl_dfs[mkt] = df
    print(f"    {mkt}: {len(df)} days")

print("  Loading liquidations ...")
all_liqs = []
for lf in LIQ_FILES:
    if os.path.exists(lf):
        with open(lf) as f:
            data = json.load(f)
        print(f"    {os.path.basename(lf)}: {len(data)} events")
        all_liqs.extend(data)
print(f"    Total: {len(all_liqs)} events")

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
        mid = m.get("marketId", "")
        mkt = MARKETS.get(mid)
        if not mkt:
            continue
        short_met = m.get("shortPositionsMetrics", {})
        long_met = m.get("longPositionsMetrics", {})
        rows.append({
            "date": ts, "hour": hour, "market": mkt,
            "long_oi": m.get("longOpenInterest", 0),
            "short_oi": m.get("shortOpenInterest", 0),
            "daily_volume": m.get("dailyVolumeUsd", 0),
            "long_count": long_met.get("positionsCount", 0),
            "short_count": short_met.get("positionsCount", 0),
            "long_avg_lev": long_met.get("averageLeverage", 0),
            "short_avg_lev": short_met.get("averageLeverage", 0),
        })

hourly = pd.DataFrame(rows)
print(f"  Hourly rows: {len(hourly)}")

hourly = hourly.sort_values(["date", "market", "hour"])
eod = hourly.groupby(["date", "market"]).last().reset_index()
vol_max = hourly.groupby(["date", "market"])["daily_volume"].max().reset_index()
vol_max.rename(columns={"daily_volume": "dv_max"}, inplace=True)
panel = eod.merge(vol_max, on=["date", "market"], how="left")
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
print(f"  Markets    : {sorted(panel['market'].unique())}")

# ===================================================================
print("\n" + "=" * 60)
print("3. MERGING PNL, REGIME, LIQUIDATIONS")
print("=" * 60)

# PnL
pnl_rows = []
for mkt, df in pnl_dfs.items():
    for _, r in df.iterrows():
        if pd.notna(r["daily_pnl"]):
            pnl_rows.append({"date": r["date"], "market": mkt, "daily_trader_pnl": r["daily_pnl"]})
pnl_panel = pd.DataFrame(pnl_rows)
panel = panel.merge(pnl_panel, on=["date", "market"], how="left")
panel["lp_pnl"] = -panel["daily_trader_pnl"]
panel["ev_per_oi"] = np.where(
    panel["total_oi"] > 0, panel["lp_pnl"] / panel["total_oi"], np.nan)
panel["ev_bps"] = panel["ev_per_oi"] * 10_000

# Regime
panel = panel.merge(fng[["date", "fng_value", "fng_class"]], on="date", how="left")


def fng_regime(v):
    if pd.isna(v): return np.nan
    if v < 30: return "Fear"
    elif v > 60: return "Greed"
    return "Neutral"


panel["regime"] = panel["fng_value"].apply(fng_regime)

# Liquidations
liq_rows = []
for rec in all_liqs:
    mid = rec.get("marketId", "")
    mkt = MARKETS.get(mid)
    if not mkt:
        continue
    ts = rec.get("timestamp")
    amt = rec.get("amountUSD", 0)
    if ts and amt:
        dt = pd.Timestamp(ts, unit="ms").normalize()
        liq_rows.append({"date": dt, "market": mkt, "liq_usd": amt})

liq_df = pd.DataFrame(liq_rows)
daily_liq = liq_df.groupby(["date", "market"]).agg(
    liq_count=("liq_usd", "count"), liq_notional=("liq_usd", "sum")).reset_index()
panel = panel.merge(daily_liq, on=["date", "market"], how="left")
panel["liq_count"] = panel["liq_count"].fillna(0)
panel["liq_notional"] = panel["liq_notional"].fillna(0)
panel["liq_per_oi"] = np.where(
    panel["total_oi"] > 0, panel["liq_notional"] / panel["total_oi"], np.nan)

print(f"  Liquidation rows matched: {len(liq_rows)}")
print(f"  PnL rows matched: {panel['lp_pnl'].notna().sum()}")

# ===================================================================
print("\n" + "=" * 60)
print("4. FINAL DATASET")
print("=" * 60)

analysis = panel.dropna(subset=["ev_per_oi", "imbalance", "regime"]).copy().reset_index(drop=True)
n_obs = len(analysis)
n_days = analysis["date"].nunique()
n_markets = analysis["market"].nunique()

print(f"  Analysis rows : {n_obs}")
print(f"  Days          : {n_days}")
print(f"  Markets       : {n_markets} -> {sorted(analysis['market'].unique())}")
print(f"  Regime counts :\n{analysis['regime'].value_counts().to_string()}")

for mkt in sorted(analysis["market"].unique()):
    sub = analysis[analysis["market"] == mkt]
    print(f"  {mkt:5s}: {len(sub):4d} obs, mean EV={sub['ev_bps'].mean():+.1f} bps, "
          f"mean imb={sub['imbalance'].mean():+.3f}, mean OI=${sub['total_oi'].mean():,.0f}")

# ===================================================================
print("\n" + "=" * 60)
print("5. DESCRIPTIVE STATISTICS")
print("=" * 60)

ev_mean = analysis["ev_bps"].mean()
ev_std = analysis["ev_bps"].std()
imb_mean = analysis["imbalance"].mean()
market_stats = analysis.groupby("market")["ev_bps"].agg(["mean", "std", "count"])
regime_stats = analysis.groupby("regime")["ev_bps"].agg(["mean", "std", "count"]).reindex(REGIME_ORDER)
desc_imbalance = analysis.groupby("market")["imbalance"].describe()

corr_cols = ["ev_bps", "imbalance", "liq_per_oi", "avg_leverage", "turnover"]
corr_mat = analysis[corr_cols].corr()

print(f"\n--- Overall EV: mean={ev_mean:.2f}, std={ev_std:.2f}, N={n_obs}")
print(f"\n--- EV by Market ---\n{market_stats.to_string()}")
print(f"\n--- EV by Regime ---\n{regime_stats.to_string()}")
print(f"\n--- Imbalance by Market ---\n{desc_imbalance[['mean','std','min','max']].to_string()}")
print(f"\n--- Correlations ---\n{corr_mat.round(3).to_string()}")

# ===================================================================
print("\n" + "=" * 60)
print("6. CHARTS")
print("=" * 60)


def savefig(fig, name):
    fig.savefig(os.path.join(CHARTS, name), dpi=200, bbox_inches="tight", facecolor=BG)
    plt.close(fig)
    print(f"  Saved {name}")


# EV time series per market
fig, ax = plt.subplots(figsize=(14, 6))
for mkt in sorted(analysis["market"].unique()):
    sub = analysis[analysis["market"] == mkt].sort_values("date")
    roll = sub.set_index("date")["ev_bps"].rolling(7, min_periods=3).mean()
    ax.plot(roll.index, roll.values, label=mkt, color=MKT_COLORS.get(mkt, "gray"),
            linewidth=1.8, alpha=0.85)
ax.axhline(0, color=ACCENT_GRAY, ls="--", lw=1, alpha=0.7)
ax.set_ylabel("EV per $ OI (bps / day)")
ax.set_title("Mid-Cap GM Pools: LP EV per $ OI (7-day rolling mean)",
             fontweight="bold", pad=10)
ax.legend(frameon=True, fancybox=True, fontsize=9, ncol=4, loc="upper left")
fig.tight_layout()
savefig(fig, "ev_timeseries.png")

# F&G time series
fng_ts = analysis[["date", "fng_value"]].drop_duplicates("date").sort_values("date")
fig, ax = plt.subplots(figsize=(13, 5.5))
ax.plot(fng_ts["date"], fng_ts["fng_value"], color=TEXT_CLR, linewidth=1.6, alpha=0.85)
ax.axhline(30, color=C_FEAR, ls="--", lw=1, alpha=0.6)
ax.axhline(60, color=C_GREED, ls="--", lw=1, alpha=0.6)
ax.fill_between(fng_ts["date"], 0, fng_ts["fng_value"],
                where=fng_ts["fng_value"] < 30, alpha=0.18, color=C_FEAR, label="Fear")
ax.fill_between(fng_ts["date"], fng_ts["fng_value"], 100,
                where=fng_ts["fng_value"] > 60, alpha=0.18, color=C_GREED, label="Greed")
ax.set_ylim(0, 100)
ax.set_ylabel("Fear & Greed Index")
ax.set_title("Crypto Fear & Greed Index", fontweight="bold", pad=10)
ax.legend(frameon=True, fancybox=True, loc="upper right", fontsize=10)
fig.tight_layout()
savefig(fig, "fng_timeseries.png")

# EV by regime box
fig, ax = plt.subplots(figsize=(8, 5.5))
sns.boxplot(data=analysis, x="regime", y="ev_bps", order=REGIME_ORDER,
            palette=REGIME_COLORS, showfliers=False, ax=ax,
            linewidth=1.2, width=0.55,
            boxprops=dict(alpha=0.85), medianprops=dict(color=TEXT_CLR, lw=2))
ax.axhline(0, color=ACCENT_GRAY, ls="--", lw=1, alpha=0.7)
ax.set_ylabel("EV per $ OI (bps / day)")
ax.set_xlabel("Fear & Greed Regime")
ax.set_title("Mid-Caps: EV by Regime", fontweight="bold", pad=10)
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
ax.set_title("Mid-Caps: Mean LP EV by Regime (+/- 95% CI)", fontweight="bold", pad=10)
for bar, val in zip(bars, regime_means):
    ypos = max(bar.get_height(), 0) + regime_se.max() * 2.5
    ax.text(bar.get_x() + bar.get_width() / 2, ypos,
            f"{val:.1f}", ha="center", va="bottom", fontsize=12, fontweight="bold",
            color=TEXT_CLR)
fig.tight_layout()
savefig(fig, "ev_by_regime_bar.png")

# EV by regime x market
fig, ax = plt.subplots(figsize=(14, 6))
sns.boxplot(data=analysis, x="regime", y="ev_bps", hue="market",
            order=REGIME_ORDER, palette=MKT_COLORS, showfliers=False, ax=ax,
            linewidth=0.8, boxprops=dict(alpha=0.8),
            medianprops=dict(color=TEXT_CLR, lw=1.2))
ax.axhline(0, color=ACCENT_GRAY, ls="--", lw=1, alpha=0.7)
ax.set_ylabel("EV per $ OI (bps / day)")
ax.set_xlabel("Fear & Greed Regime")
ax.set_title("Mid-Caps: EV by Regime and Market", fontweight="bold", pad=10)
ax.legend(title="Market", frameon=True, fancybox=True, fontsize=9, ncol=4)
fig.tight_layout()
savefig(fig, "ev_by_regime_market.png")

# Imbalance vs EV — all markets pooled
fig, ax = plt.subplots(figsize=(9, 5.5))
for mkt in sorted(analysis["market"].unique()):
    sub = analysis[analysis["market"] == mkt]
    ax.scatter(sub["imbalance"], sub["ev_bps"], alpha=0.35, s=18,
               color=MKT_COLORS.get(mkt, "gray"), label=mkt,
               edgecolors="white", linewidths=0.2)
z = np.polyfit(analysis["imbalance"].dropna(),
               analysis.loc[analysis["imbalance"].notna(), "ev_bps"], 2)
xr = np.linspace(analysis["imbalance"].min(), analysis["imbalance"].max(), 100)
ax.plot(xr, np.polyval(z, xr), color=TEXT_CLR, lw=2, alpha=0.8)
ax.axhline(0, color=ACCENT_GRAY, ls="--", lw=0.8, alpha=0.6)
ax.set_xlabel("Imbalance (long-short / total)")
ax.set_ylabel("EV per $ OI (bps / day)")
ax.set_title("Mid-Caps: Imbalance vs LP EV (pooled)", fontweight="bold", pad=10)
ax.legend(frameon=True, fancybox=True, fontsize=9, ncol=4, loc="upper left")
fig.tight_layout()
savefig(fig, "imbalance_vs_ev.png")

# Imbalance time series
fig, ax = plt.subplots(figsize=(14, 6))
for mkt in sorted(analysis["market"].unique()):
    sub = analysis[analysis["market"] == mkt].sort_values("date")
    ax.plot(sub["date"], sub["imbalance"], label=mkt,
            color=MKT_COLORS.get(mkt, "gray"), linewidth=1.5, alpha=0.8)
ax.axhline(0, color=ACCENT_GRAY, ls=":", lw=1, alpha=0.5)
ax.set_ylabel("Imbalance (long-short / total)")
ax.set_title("Mid-Caps: OI Imbalance Over Time", fontweight="bold", pad=10)
ax.legend(frameon=True, fancybox=True, fontsize=9, ncol=4)
fig.tight_layout()
savefig(fig, "imbalance_timeseries.png")

# Liq vs EV
fig, ax = plt.subplots(figsize=(9, 5.5))
for mkt in sorted(analysis["market"].unique()):
    sub = analysis[analysis["market"] == mkt]
    ax.scatter(sub["liq_per_oi"] * 10000, sub["ev_bps"], alpha=0.35, s=18,
               color=MKT_COLORS.get(mkt, "gray"), label=mkt,
               edgecolors="white", linewidths=0.2)
ax.set_xlabel("Liquidation Notional / OI (bps)")
ax.set_ylabel("EV per $ OI (bps / day)")
ax.set_title("Mid-Caps: Liquidation Intensity vs LP EV", fontweight="bold", pad=10)
ax.legend(frameon=True, fancybox=True, fontsize=9, ncol=4)
fig.tight_layout()
savefig(fig, "liq_vs_ev.png")

# Correlation heatmap
fig, ax = plt.subplots(figsize=(7.5, 6))
mask_tri = np.triu(np.ones_like(corr_mat, dtype=bool), k=1)
cmap_heat = sns.diverging_palette(10, 150, s=80, l=55, as_cmap=True)
sns.heatmap(corr_mat, mask=mask_tri, annot=True, fmt=".2f", cmap=cmap_heat,
            center=0, vmin=-1, vmax=1, square=True, linewidths=1.2, ax=ax,
            linecolor=BG, annot_kws={"fontsize": 11, "fontweight": "bold"},
            xticklabels=["EV", "Imbalance", "Liq/OI", "Avg Lev", "Turnover"],
            yticklabels=["EV", "Imbalance", "Liq/OI", "Avg Lev", "Turnover"])
ax.set_title("Mid-Caps: Correlation Matrix", fontweight="bold", pad=14)
fig.tight_layout()
savefig(fig, "correlation_heatmap.png")

# ===================================================================
print("\n" + "=" * 60)
print("7. REGRESSION")
print("=" * 60)

reg = analysis.copy()
reg["imbalance_sq"] = reg["imbalance"] ** 2
reg["regime_greed"] = (reg["regime"] == "Greed").astype(int)
reg["regime_fear"] = (reg["regime"] == "Fear").astype(int)

# Market dummies (AAVE as reference)
mkt_list = sorted(analysis["market"].unique())
ref_mkt = mkt_list[0]  # AAVE
mkt_dummies = []
for mkt in mkt_list[1:]:
    col = f"mkt_{mkt.lower()}"
    reg[col] = (reg["market"] == mkt).astype(int)
    mkt_dummies.append(col)

X1_cols = ["imbalance", "imbalance_sq", "regime_greed", "regime_fear",
           "liq_per_oi", "avg_leverage", "turnover"] + mkt_dummies
X1 = sm.add_constant(reg[X1_cols].astype(float))
y = reg["ev_bps"].astype(float)
valid = X1.notna().all(axis=1) & y.notna()
X1, y_clean = X1[valid], y[valid]

model1 = sm.OLS(y_clean, X1).fit(cov_type="HAC", cov_kwds={"maxlags": 7})
print("\n--- Model 1: Main Effects ---")
print(model1.summary())

# Model 2: interactions
reg2 = reg.loc[valid].copy()
reg2["imb_x_greed"] = reg2["imbalance"] * reg2["regime_greed"]
reg2["imb_x_fear"] = reg2["imbalance"] * reg2["regime_fear"]
X2_cols = X1_cols + ["imb_x_greed", "imb_x_fear"]
X2 = sm.add_constant(reg2[X2_cols].astype(float))
y2 = reg2["ev_bps"].astype(float)
model2 = sm.OLS(y2, X2).fit(cov_type="HAC", cov_kwds={"maxlags": 7})
print("\n--- Model 2: With Interactions ---")
print(model2.summary())

imb_coef = model1.params["imbalance"]
imb_t = model1.tvalues["imbalance"]
imb_p = model1.pvalues["imbalance"]
print(f"\n  Imbalance: {imb_coef:+.4f} bps (t={imb_t:.2f}, p={imb_p:.4f})")


# ===================================================================
print("\n" + "=" * 60)
print("8. WRITING MARKDOWN")
print("=" * 60)


def coef_row(model, name, label=None):
    label = label or name
    c = model.params[name]
    se = model.bse[name]
    t = model.tvalues[name]
    p = model.pvalues[name]
    sig = "***" if p < 0.001 else "**" if p < 0.01 else "*" if p < 0.05 else ""
    return f"| {label} | {c:+.4f} | {se:.4f} | {t:.2f} | {p:.4f} | {sig} |"


label_map = {
    "const": "Intercept", "imbalance": "Imbalance", "imbalance_sq": "Imbalance²",
    "regime_greed": "Greed regime", "regime_fear": "Fear regime",
    "liq_per_oi": "Liquidations / OI", "avg_leverage": "Avg leverage",
    "turnover": "Turnover", "imb_x_greed": "Imbalance x Greed",
    "imb_x_fear": "Imbalance x Fear",
}
for col in mkt_dummies:
    label_map[col] = f"Market: {col.replace('mkt_','').upper()}"

m1_rows = [coef_row(model1, c, label_map.get(c, c)) for c in ["const"] + X1_cols]
m2_rows = [coef_row(model2, c, label_map.get(c, c)) for c in ["const"] + X2_cols]

# Market stats table
mkt_table = ""
for mkt in sorted(market_stats.index):
    mkt_table += f"| {mkt} | {market_stats.loc[mkt,'mean']:.2f} | {market_stats.loc[mkt,'std']:.2f} | {int(market_stats.loc[mkt,'count'])} | {desc_imbalance.loc[mkt,'mean']:.3f} | {desc_imbalance.loc[mkt,'std']:.3f} |\n"

md = f"""# Mid-Cap GMX GM Pools: Collective LP EV Analysis

## 1. Objective

Collective analysis of 7 mid-cap GMX perpetual markets (AAVE, ARB, DOGE, GMX, HYPE,
TAO, XRP) using the same EV-per-dollar-OI framework as the large-cap analyses.

---

## 2. Data

| Source | Description |
|--------|-------------|
| `GMXChartPoints_original.json` | {len(gmx_raw)} hourly snapshots (all markets) |
| `GMX_*_gross_realized_pnl.csv` | Daily cumulative trader PnL per market |
| `MidCapLiquidations.json` + `AAVELiquidations.json` | {len(all_liqs)} liquidation events |
| `fear_greed.csv` | Crypto Fear & Greed Index |

**Panel:** {n_obs} observations, {n_markets} markets, {n_days} days.
No volatility control (per-asset price series unavailable).

---

## 3. Descriptive Statistics

### EV and Imbalance by Market

| Market | Mean EV (bps) | Std | N | Mean Imbalance | Std Imb |
|--------|-------------|-----|---|----------------|---------|
{mkt_table}

### EV by Regime

| Regime | Mean (bps) | Std | N |
|--------|-----------|-----|---|
| Fear | {regime_stats.loc['Fear','mean']:.2f} | {regime_stats.loc['Fear','std']:.2f} | {int(regime_stats.loc['Fear','count'])} |
| Neutral | {regime_stats.loc['Neutral','mean']:.2f} | {regime_stats.loc['Neutral','std']:.2f} | {int(regime_stats.loc['Neutral','count'])} |
| Greed | {regime_stats.loc['Greed','mean']:.2f} | {regime_stats.loc['Greed','std']:.2f} | {int(regime_stats.loc['Greed','count'])} |

---

## 4. Charts

![EV Time Series](MedCaps/ev_timeseries.png)
![F&G Index](MedCaps/fng_timeseries.png)
![EV by Regime](MedCaps/ev_by_regime_box.png)
![EV by Regime Bar](MedCaps/ev_by_regime_bar.png)
![EV by Regime x Market](MedCaps/ev_by_regime_market.png)
![Imbalance vs EV](MedCaps/imbalance_vs_ev.png)
![Imbalance Time Series](MedCaps/imbalance_timeseries.png)
![Liq vs EV](MedCaps/liq_vs_ev.png)
![Correlations](MedCaps/correlation_heatmap.png)

---

## 5. Regression

### Model 1 — Main Effects (HAC SE, 7 lags)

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

## 6. Key Findings

- **Imbalance linear:** {imb_coef:+.2f} bps (p = {imb_p:.4f}) — {"not significant" if imb_p > 0.05 else "significant"}
- **Imbalance²:** {model1.params['imbalance_sq']:+.2f} bps (p = {model1.pvalues['imbalance_sq']:.4f}) — {"significant U-shape" if model1.pvalues['imbalance_sq'] < 0.05 else "not significant"}
- **Liq/OI:** {model1.params['liq_per_oi']:+.2f} bps (p = {model1.pvalues['liq_per_oi']:.4f})
- **Imbalance-EV correlation:** {corr_mat.loc['ev_bps','imbalance']:.3f}

{"Same pattern as large-cap analysis: liquidations dominate LP returns, imbalance is a non-factor." if imb_p > 0.05 else "Imbalance shows a measurable effect in mid-caps, but the practical magnitude vs liquidation intensity should be compared."}

---

*Generated {datetime.now().strftime('%Y-%m-%d %H:%M')} by medcap_ev_analysis.py*
"""

out = os.path.join(CHARTS, "RESULTS_MEDCAPS.md")
with open(out, "w") as f:
    f.write(md)
print(f"  Saved {out}")

print("\n" + "=" * 60)
print("DONE.")
print("=" * 60)
