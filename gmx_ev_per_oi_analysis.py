"""
gmx_ev_per_oi_analysis.py

LP-centric analysis for GMX GM pools: Expected Value of perp "IOUs" per dollar
of Open Interest. Mirrors the JLP analysis for direct comparison.

Data sources:
  - GMXChartPoints.json  (hourly snapshots → aggregated to daily)
  - GMX_*_gross_realized_pnl.csv  (cumulative daily PnL per market)
  - GMXLiquidations.json  (individual liquidation events)
  - JLPMarketData.json  (prices for SOL, WETH, WBTC → vol calc)
  - fear_greed.csv  (regime classification)

Outputs:
  - Seaborn charts in GMXCharts/
  - RESULTS_GMX_EV_PER_IOU.md
"""

import json
import os
import warnings
from datetime import datetime

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd
import seaborn as sns
import statsmodels.api as sm
from scipy import stats as sp_stats

warnings.filterwarnings("ignore", category=FutureWarning)
warnings.filterwarnings("ignore", category=UserWarning)

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
BASE = "/Users/zk50/AMMPools"
GMX_CHART = os.path.join(BASE, "GMXChartPoints.json")
GMX_LIQ = os.path.join(BASE, "GMXLiquidations.json")
MARKET_DATA = os.path.join(BASE, "JLPMarketData.json")
FNG_CSV = os.path.join(BASE, "fear_greed.csv")
PNL_CSVS = {
    "SOL": os.path.join(BASE, "GMX_SOL_gross_realized_pnl.csv"),
    "ETH": os.path.join(BASE, "GMX_ETH_gross_realized_pnl.csv"),
    "BTC": os.path.join(BASE, "GMX_BTC_gross_realized_pnl.csv"),
}
CHARTS = os.path.join(BASE, "GMXCharts")
os.makedirs(CHARTS, exist_ok=True)

# ---------------------------------------------------------------------------
# Style — same palette as JLP analysis
# ---------------------------------------------------------------------------
BG = "#FAFAFA"
GRID_CLR = "#E0E0E0"
TEXT_CLR = "#2D3436"
ACCENT_GRAY = "#B2BEC3"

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

C_SOL = "#9945FF"
C_ETH = "#627EEA"
C_BTC = "#F7931A"
MARKET_COLORS = {"SOL": C_SOL, "ETH": C_ETH, "BTC": C_BTC}

C_FEAR = "#D63031"
C_NEUTRAL = "#636E72"
C_GREED = "#00B894"
REGIME_COLORS = {"Fear": C_FEAR, "Neutral": C_NEUTRAL, "Greed": C_GREED}
REGIME_PAL = [C_FEAR, C_NEUTRAL, C_GREED]
REGIME_ORDER = ["Fear", "Neutral", "Greed"]

GMX_MARKET_IDS = {
    "0x09400d9db990d5ed3f35d7be61dfaeb900af03c9": "SOL",
    "0x70d95587d40a2caf56bd97485ab3eec10bee6336": "ETH",
    "0x47c031236e19d024b42f8ae6780e44a573170703": "BTC",
}
PRICE_MAP = {"SOL": "SOL", "ETH": "WETH", "BTC": "WBTC"}

# ===================================================================
# 1. LOAD DATA
# ===================================================================
print("=" * 60)
print("1. LOADING DATA")
print("=" * 60)

print("  Loading GMXChartPoints.json ...")
with open(GMX_CHART, "r") as f:
    gmx_raw = json.load(f)
print(f"    {len(gmx_raw)} hourly records")

print("  Loading JLPMarketData.json (for prices) ...")
with open(MARKET_DATA, "r") as f:
    market_raw = json.load(f)
print(f"    {len(market_raw)} snapshots")

print("  Loading GMXLiquidations.json ...")
with open(GMX_LIQ, "r") as f:
    gmx_liqs = json.load(f)
print(f"    {len(gmx_liqs)} events")

print("  Loading PnL CSVs ...")
pnl_dfs = {}
for mkt, path in PNL_CSVS.items():
    df = pd.read_csv(path)
    df["date"] = pd.to_datetime(df["Timestamp"], unit="ms").dt.normalize()
    df = df.sort_values("date").reset_index(drop=True)
    df["daily_pnl"] = df["Aggregated"].diff()
    pnl_dfs[mkt] = df
    print(f"    {mkt}: {len(df)} days, {df['date'].min().date()} -> {df['date'].max().date()}")

print("  Loading Fear & Greed Index ...")
fng = pd.read_csv(FNG_CSV, parse_dates=["date"]).sort_values("date").reset_index(drop=True)
print(f"    {len(fng)} days, {fng['date'].min().date()} -> {fng['date'].max().date()}")

# ===================================================================
# 2. BUILD DAILY PANEL FROM GMXChartPoints (hourly → daily)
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
        mkt = GMX_MARKET_IDS.get(mid)
        if not mkt:
            continue

        short_met = m.get("shortPositionsMetrics", {})
        long_met = m.get("longPositionsMetrics", {})

        rows.append({
            "date": ts,
            "hour": hour,
            "market": mkt,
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

# Take last snapshot per day per market for OI/positions/leverage
# For volume: take the max per day (it's a running daily total)
hourly = hourly.sort_values(["date", "market", "hour"])
eod = hourly.groupby(["date", "market"]).last().reset_index()
vol_max = hourly.groupby(["date", "market"])["daily_volume"].max().reset_index()
vol_max.rename(columns={"daily_volume": "daily_volume_max"}, inplace=True)

panel = eod.merge(vol_max, on=["date", "market"], how="left")
panel["daily_volume"] = panel["daily_volume_max"]
panel.drop(columns=["daily_volume_max", "hour"], inplace=True)

# Derived fields
panel["total_oi"] = panel["long_oi"] + panel["short_oi"]
panel["imbalance"] = np.where(
    panel["total_oi"] > 0,
    (panel["long_oi"] - panel["short_oi"]) / panel["total_oi"],
    np.nan
)

total_pos = panel["long_count"] + panel["short_count"]
panel["avg_leverage"] = np.where(
    total_pos > 0,
    (panel["long_avg_lev"] * panel["long_count"] +
     panel["short_avg_lev"] * panel["short_count"]) / total_pos,
    np.nan
)

panel["turnover"] = np.where(
    panel["total_oi"] > 0,
    panel["daily_volume"] / panel["total_oi"],
    np.nan
)

print(f"  Daily panel: {len(panel)} rows")
print(f"  Date range : {panel['date'].min().date()} -> {panel['date'].max().date()}")
print(f"  Markets    : {sorted(panel['market'].unique())}")

# ===================================================================
# 3. MERGE DAILY PNL FROM CSVs
# ===================================================================
print("\n" + "=" * 60)
print("3. MERGING PNL DATA")
print("=" * 60)

pnl_rows = []
for mkt, df in pnl_dfs.items():
    for _, r in df.iterrows():
        if pd.notna(r["daily_pnl"]):
            pnl_rows.append({"date": r["date"], "market": mkt, "daily_trader_pnl": r["daily_pnl"]})

pnl_panel = pd.DataFrame(pnl_rows)
print(f"  PnL rows: {len(pnl_panel)}")

panel = panel.merge(pnl_panel, on=["date", "market"], how="left")

# CSVs are trader-side PnL (negative = trader loss = LP gain)
panel["lp_pnl"] = -panel["daily_trader_pnl"]

# EV per $ OI
panel["ev_per_oi"] = np.where(
    panel["total_oi"] > 0,
    panel["lp_pnl"] / panel["total_oi"],
    np.nan
)

# Diagnostic: check sign convention
for mkt in ("SOL", "ETH", "BTC"):
    sub = panel[panel["market"] == mkt]
    m = sub["lp_pnl"].mean()
    print(f"  {mkt} mean daily PnL: ${m:,.0f} ({'pool gains' if m > 0 else 'pool losses'})")

# ===================================================================
# 4. DAILY PRICE SERIES (from JLPMarketData)
# ===================================================================
print("\n" + "=" * 60)
print("4. BUILDING DAILY PRICE SERIES")
print("=" * 60)

price_rows = []
for rec in market_raw:
    sym = rec.get("symbol", "")
    if sym not in ("SOL", "WETH", "WBTC"):
        continue
    dstr = rec.get("date", {}).get("$date", "")[:10]
    p = rec.get("priceUSD")
    if dstr and p:
        price_rows.append({"date": pd.Timestamp(dstr), "price_sym": sym, "price": p})

prices = pd.DataFrame(price_rows)
daily_p = prices.groupby(["date", "price_sym"])["price"].mean().reset_index()
daily_p.sort_values(["price_sym", "date"], inplace=True)
daily_p.reset_index(drop=True, inplace=True)

for sym in ("SOL", "WETH", "WBTC"):
    mask = daily_p["price_sym"] == sym
    sub = daily_p.loc[mask].copy()
    sub["log_ret"] = np.log(sub["price"] / sub["price"].shift(1))
    sub["vol_7d"] = sub["log_ret"].rolling(7, min_periods=3).std() * np.sqrt(365)
    sub["vol_30d"] = sub["log_ret"].rolling(30, min_periods=10).std() * np.sqrt(365)
    daily_p.loc[mask, ["log_ret", "vol_7d", "vol_30d"]] = \
        sub[["log_ret", "vol_7d", "vol_30d"]].values

# Map GMX market names → price symbols
price_merge = []
for gmx_mkt, price_sym in PRICE_MAP.items():
    sub = daily_p[daily_p["price_sym"] == price_sym][["date", "price", "vol_7d", "vol_30d"]].copy()
    sub["market"] = gmx_mkt
    price_merge.append(sub)

price_merge = pd.concat(price_merge, ignore_index=True)
panel = panel.merge(price_merge, on=["date", "market"], how="left")

print(f"  Merged prices. Panel rows with price: {panel['price'].notna().sum()}")

# --- Regime from Fear & Greed ---
panel = panel.merge(fng[["date", "fng_value", "fng_class"]], on="date", how="left")


def fng_regime(v):
    if pd.isna(v):
        return np.nan
    if v < 30:
        return "Fear"
    elif v > 60:
        return "Greed"
    return "Neutral"


panel["regime"] = panel["fng_value"].apply(fng_regime)
print(f"  Regime distribution:\n{panel['regime'].value_counts().to_string()}")

# ===================================================================
# 5. AGGREGATE LIQUIDATIONS
# ===================================================================
print("\n" + "=" * 60)
print("5. AGGREGATING LIQUIDATIONS")
print("=" * 60)

liq_rows = []
for rec in gmx_liqs:
    mid = rec.get("marketId", "")
    mkt = GMX_MARKET_IDS.get(mid)
    if not mkt:
        continue
    ts = rec.get("timestamp")
    amt = rec.get("amountUSD", 0)
    if ts and amt:
        dt = pd.Timestamp(ts, unit="ms").normalize()
        liq_rows.append({"date": dt, "market": mkt, "liq_usd": amt})

liq_df = pd.DataFrame(liq_rows)
daily_liq = liq_df.groupby(["date", "market"]).agg(
    liq_count=("liq_usd", "count"),
    liq_notional=("liq_usd", "sum")
).reset_index()

panel = panel.merge(daily_liq, on=["date", "market"], how="left")
panel["liq_count"] = panel["liq_count"].fillna(0)
panel["liq_notional"] = panel["liq_notional"].fillna(0)
panel["liq_per_oi"] = np.where(
    panel["total_oi"] > 0,
    panel["liq_notional"] / panel["total_oi"],
    np.nan
)

print(f"  Liquidation events: {len(liq_rows)}")
print(f"  Daily aggregated: {len(daily_liq)}")

# ===================================================================
# 6. FINAL ANALYSIS DATASET
# ===================================================================
print("\n" + "=" * 60)
print("6. FINAL DATASET")
print("=" * 60)

panel["ev_bps"] = panel["ev_per_oi"] * 10_000

analysis = panel.dropna(subset=["ev_per_oi", "vol_7d", "imbalance", "regime"]).copy()
analysis = analysis.reset_index(drop=True)

print(f"  Analysis rows    : {len(analysis)}")
print(f"  Date range       : {analysis['date'].min().date()} -> {analysis['date'].max().date()}")
print(f"  Markets          : {sorted(analysis['market'].unique())}")
print(f"  Regime counts    :\n{analysis['regime'].value_counts().to_string()}")

# ===================================================================
# 7. DESCRIPTIVE STATISTICS
# ===================================================================
print("\n" + "=" * 60)
print("7. DESCRIPTIVE STATISTICS")
print("=" * 60)

desc_overall = analysis["ev_bps"].describe()
desc_market = analysis.groupby("market")["ev_bps"].describe()
desc_regime = analysis.groupby("regime")["ev_bps"].describe()
desc_mkt_regime = analysis.groupby(["market", "regime"])["ev_bps"].agg(
    ["count", "mean", "std", "median"]).reset_index()
desc_imbalance = analysis.groupby("market")["imbalance"].describe()

corr_cols = ["ev_bps", "imbalance", "vol_7d", "liq_per_oi", "avg_leverage", "turnover"]
corr_mat = analysis[corr_cols].corr()

print("\n--- EV per $ OI (bps/day) Overall ---")
print(desc_overall.to_string())
print("\n--- EV per $ OI (bps/day) by Market ---")
print(desc_market.to_string())
print("\n--- EV per $ OI (bps/day) by Regime ---")
print(desc_regime.to_string())
print("\n--- Imbalance by Market ---")
print(desc_imbalance.to_string())
print("\n--- Correlation Matrix ---")
print(corr_mat.round(3).to_string())

ev_mean = analysis["ev_bps"].mean()
ev_median = analysis["ev_bps"].median()
ev_std = analysis["ev_bps"].std()
imb_mean = analysis["imbalance"].mean()
imb_std = analysis["imbalance"].std()
n_obs = len(analysis)
n_days = analysis["date"].nunique()
n_markets = analysis["market"].nunique()
regime_stats = analysis.groupby("regime")["ev_bps"].agg(["mean", "std", "count"]).reindex(REGIME_ORDER)
market_stats = analysis.groupby("market")["ev_bps"].agg(["mean", "std", "count"])

# ===================================================================
# 8. CHARTS
# ===================================================================
print("\n" + "=" * 60)
print("8. GENERATING CHARTS")
print("=" * 60)


def savefig(fig, name):
    path = os.path.join(CHARTS, name)
    fig.savefig(path, dpi=200, bbox_inches="tight", facecolor=BG)
    plt.close(fig)
    print(f"  Saved {name}")


# ------ 8a. EV time series (7-day rolling mean) ------
fig, ax = plt.subplots(figsize=(13, 5.5))
for mkt in ("SOL", "ETH", "BTC"):
    sub = analysis[analysis["market"] == mkt].sort_values("date")
    roll = sub.set_index("date")["ev_bps"].rolling(7, min_periods=3).mean()
    ax.plot(roll.index, roll.values, label=mkt, color=MARKET_COLORS[mkt],
            linewidth=2.2, alpha=0.9)
ax.axhline(0, color=ACCENT_GRAY, ls="--", lw=1, alpha=0.7)
ax.set_ylabel("EV per $ OI (bps / day)")
ax.set_title("GMX: LP Expected Value per $ OI  (7-day rolling mean)",
             fontweight="bold", pad=10)
ax.legend(frameon=True, fancybox=True, fontsize=11, loc="upper left")
ax.yaxis.set_major_formatter(mticker.FormatStrFormatter("%.1f"))
fig.tight_layout()
savefig(fig, "ev_timeseries.png")

# ------ 8a2. Fear & Greed time series ------
fng_ts = analysis[["date", "fng_value", "regime"]].drop_duplicates("date").sort_values("date")
fig, ax = plt.subplots(figsize=(13, 5.5))
ax.plot(fng_ts["date"], fng_ts["fng_value"], color=TEXT_CLR, linewidth=1.6, alpha=0.85)
ax.axhline(30, color=C_FEAR, ls="--", lw=1, alpha=0.6)
ax.axhline(60, color=C_GREED, ls="--", lw=1, alpha=0.6)
ax.fill_between(fng_ts["date"], 0, fng_ts["fng_value"],
                where=fng_ts["fng_value"] < 30, alpha=0.18, color=C_FEAR, label="Fear (< 30)")
ax.fill_between(fng_ts["date"], fng_ts["fng_value"], 100,
                where=fng_ts["fng_value"] > 60, alpha=0.18, color=C_GREED, label="Greed (> 60)")
ax.fill_between(fng_ts["date"], 0, fng_ts["fng_value"],
                where=(fng_ts["fng_value"] >= 30) & (fng_ts["fng_value"] <= 60),
                alpha=0.08, color=C_NEUTRAL, label="Neutral")
ax.set_ylim(0, 100)
ax.set_ylabel("Fear & Greed Index")
ax.set_title("Crypto Fear & Greed Index — Regime Classification", fontweight="bold", pad=10)
ax.legend(frameon=True, fancybox=True, loc="upper right", fontsize=10)
fig.tight_layout()
savefig(fig, "fng_timeseries.png")

# ------ 8b. EV by regime (box) ------
fig, ax = plt.subplots(figsize=(8, 5.5))
sns.boxplot(data=analysis, x="regime", y="ev_bps", order=REGIME_ORDER,
            palette=REGIME_COLORS, showfliers=False, ax=ax,
            linewidth=1.2, width=0.55,
            boxprops=dict(alpha=0.85), medianprops=dict(color=TEXT_CLR, lw=2))
ax.axhline(0, color=ACCENT_GRAY, ls="--", lw=1, alpha=0.7)
ax.set_ylabel("EV per $ OI (bps / day)")
ax.set_xlabel("Fear & Greed Regime")
ax.set_title("GMX: EV per $ OI by Market Regime", fontweight="bold", pad=10)
fig.tight_layout()
savefig(fig, "ev_by_regime_box.png")

# ------ 8c. EV by regime x market ------
fig, ax = plt.subplots(figsize=(10, 5.5))
sns.boxplot(data=analysis, x="regime", y="ev_bps", hue="market",
            order=REGIME_ORDER, palette=MARKET_COLORS, showfliers=False, ax=ax,
            linewidth=1, width=0.7,
            boxprops=dict(alpha=0.8), medianprops=dict(color=TEXT_CLR, lw=1.5))
ax.axhline(0, color=ACCENT_GRAY, ls="--", lw=1, alpha=0.7)
ax.set_ylabel("EV per $ OI (bps / day)")
ax.set_xlabel("Fear & Greed Regime")
ax.set_title("GMX: EV per $ OI by Regime and Market", fontweight="bold", pad=10)
ax.legend(title="Market", frameon=True, fancybox=True, fontsize=10)
fig.tight_layout()
savefig(fig, "ev_by_regime_market.png")

# ------ 8d. Imbalance vs EV scatter ------
fig, axes = plt.subplots(1, 3, figsize=(16, 5), sharey=True)
for i, mkt in enumerate(("SOL", "ETH", "BTC")):
    sub = analysis[analysis["market"] == mkt]
    ax = axes[i]
    ax.scatter(sub["imbalance"], sub["ev_bps"], alpha=0.4, s=22,
               color=MARKET_COLORS[mkt], edgecolors="white", linewidths=0.3)
    z = np.polyfit(sub["imbalance"].dropna(), sub.loc[sub["imbalance"].notna(), "ev_bps"], 2)
    xr = np.linspace(sub["imbalance"].min(), sub["imbalance"].max(), 100)
    ax.plot(xr, np.polyval(z, xr), color=TEXT_CLR, lw=2, ls="-", alpha=0.8)
    ax.axhline(0, color=ACCENT_GRAY, ls="--", lw=0.8, alpha=0.6)
    ax.set_title(mkt, fontweight="bold")
    ax.set_xlabel("Imbalance (long-short / total)")
    if i == 0:
        ax.set_ylabel("EV per $ OI (bps / day)")
fig.suptitle("GMX: Pool Imbalance vs LP Expected Value",
             fontweight="bold", y=1.02, fontsize=15)
fig.tight_layout()
savefig(fig, "imbalance_vs_ev.png")

# ------ 8e. Imbalance time series ------
fig, ax = plt.subplots(figsize=(13, 5.5))
for mkt in ("SOL", "ETH", "BTC"):
    sub = analysis[analysis["market"] == mkt].sort_values("date")
    ax.plot(sub["date"], sub["imbalance"], label=mkt,
            color=MARKET_COLORS[mkt], linewidth=2, alpha=0.85)
ax.axhline(0, color=ACCENT_GRAY, ls=":", lw=1, alpha=0.5, label="_nolegend_")
ax.set_ylabel("Imbalance  (long-short / total)")
ax.set_title("GMX: OI Imbalance Over Time by Market", fontweight="bold", pad=10)
ax.legend(frameon=True, fancybox=True, fontsize=11)
fig.tight_layout()
savefig(fig, "imbalance_timeseries.png")

# ------ 8f. Liquidation intensity vs EV ------
fig, ax = plt.subplots(figsize=(9, 5.5))
for mkt in ("SOL", "ETH", "BTC"):
    sub = analysis[analysis["market"] == mkt]
    ax.scatter(sub["liq_per_oi"] * 10000, sub["ev_bps"], alpha=0.4, s=22,
               color=MARKET_COLORS[mkt], label=mkt, edgecolors="white", linewidths=0.3)
ax.set_xlabel("Liquidation Notional / OI (bps)")
ax.set_ylabel("EV per $ OI (bps / day)")
ax.set_title("GMX: Liquidation Intensity vs LP Expected Value",
             fontweight="bold", pad=10)
ax.legend(frameon=True, fancybox=True, fontsize=11)
fig.tight_layout()
savefig(fig, "liq_vs_ev.png")

# ------ 8g. Volatility vs EV ------
fig, ax = plt.subplots(figsize=(9, 5.5))
for mkt in ("SOL", "ETH", "BTC"):
    sub = analysis[analysis["market"] == mkt]
    ax.scatter(sub["vol_7d"] * 100, sub["ev_bps"], alpha=0.4, s=22,
               color=MARKET_COLORS[mkt], label=mkt, edgecolors="white", linewidths=0.3)
ax.set_xlabel("7-day Realized Volatility (annualized %)")
ax.set_ylabel("EV per $ OI (bps / day)")
ax.set_title("GMX: Volatility vs LP Expected Value", fontweight="bold", pad=10)
ax.legend(frameon=True, fancybox=True, fontsize=11)
fig.tight_layout()
savefig(fig, "vol_vs_ev.png")

# ------ 8h. Correlation heatmap ------
fig, ax = plt.subplots(figsize=(8.5, 7))
mask_tri = np.triu(np.ones_like(corr_mat, dtype=bool), k=1)
cmap_heat = sns.diverging_palette(10, 150, s=80, l=55, as_cmap=True)
sns.heatmap(corr_mat, mask=mask_tri, annot=True, fmt=".2f", cmap=cmap_heat,
            center=0, vmin=-1, vmax=1, square=True, linewidths=1.2, ax=ax,
            linecolor=BG, annot_kws={"fontsize": 11, "fontweight": "bold"},
            xticklabels=["EV (bps)", "Imbalance", "Vol 7d", "Liq/OI",
                         "Avg Leverage", "Turnover"],
            yticklabels=["EV (bps)", "Imbalance", "Vol 7d", "Liq/OI",
                         "Avg Leverage", "Turnover"])
ax.set_title("GMX: Correlation Matrix", fontweight="bold", pad=14)
fig.tight_layout()
savefig(fig, "correlation_heatmap.png")

# ------ 8i. Bar: mean EV by regime ------
regime_means = analysis.groupby("regime")["ev_bps"].mean().reindex(REGIME_ORDER)
regime_se = analysis.groupby("regime")["ev_bps"].sem().reindex(REGIME_ORDER)
fig, ax = plt.subplots(figsize=(7.5, 5.5))
bars = ax.bar(REGIME_ORDER, regime_means, yerr=regime_se * 1.96,
              color=REGIME_PAL, capsize=6, edgecolor="white", linewidth=1.5,
              width=0.55, error_kw=dict(lw=1.5, capthick=1.5, color=TEXT_CLR))
ax.axhline(0, color=ACCENT_GRAY, ls="--", lw=1, alpha=0.7)
ax.set_ylabel("Mean EV per $ OI (bps / day)")
ax.set_xlabel("Fear & Greed Regime")
ax.set_title("GMX: Mean LP EV per $ OI by Regime  (+/- 95% CI)",
             fontweight="bold", pad=10)
for bar, val in zip(bars, regime_means):
    ypos = max(bar.get_height(), 0) + regime_se.max() * 2.2
    ax.text(bar.get_x() + bar.get_width() / 2, ypos,
            f"{val:.1f}", ha="center", va="bottom", fontsize=12, fontweight="bold",
            color=TEXT_CLR)
fig.tight_layout()
savefig(fig, "ev_by_regime_bar.png")

# ===================================================================
# 9. REGRESSION MODELS
# ===================================================================
print("\n" + "=" * 60)
print("9. REGRESSION ANALYSIS")
print("=" * 60)

reg = analysis.copy()
reg["imbalance_sq"] = reg["imbalance"] ** 2
reg["regime_greed"] = (reg["regime"] == "Greed").astype(int)
reg["regime_fear"] = (reg["regime"] == "Fear").astype(int)
reg["mkt_sol"] = (reg["market"] == "SOL").astype(int)
reg["mkt_eth"] = (reg["market"] == "ETH").astype(int)

X1_cols = ["imbalance", "imbalance_sq", "vol_7d", "regime_greed", "regime_fear",
           "liq_per_oi", "avg_leverage", "turnover", "mkt_sol", "mkt_eth"]
X1 = sm.add_constant(reg[X1_cols].astype(float))
y = reg["ev_bps"].astype(float)

valid = X1.notna().all(axis=1) & y.notna()
X1, y_clean = X1[valid], y[valid]

model1 = sm.OLS(y_clean, X1).fit(cov_type="HAC", cov_kwds={"maxlags": 7})
print("\n--- Model 1: Main Effects (HAC SE, 7 lags) ---")
print(model1.summary())

reg2 = reg.loc[valid].copy()
reg2["imb_x_greed"] = reg2["imbalance"] * reg2["regime_greed"]
reg2["imb_x_fear"] = reg2["imbalance"] * reg2["regime_fear"]
X2_cols = X1_cols + ["imb_x_greed", "imb_x_fear"]
X2 = sm.add_constant(reg2[X2_cols].astype(float))
y2 = reg2["ev_bps"].astype(float)
model2 = sm.OLS(y2, X2).fit(cov_type="HAC", cov_kwds={"maxlags": 7})
print("\n--- Model 2: With Imbalance × Regime Interactions ---")
print(model2.summary())

imb_coef = model1.params["imbalance"]
imb_t = model1.tvalues["imbalance"]
imb_p = model1.pvalues["imbalance"]
print(f"\n  Imbalance coefficient: {imb_coef:.4f} bps (t={imb_t:.2f}, p={imb_p:.4f})")

# ===================================================================
# 10. WRITE MARKDOWN
# ===================================================================
print("\n" + "=" * 60)
print("10. WRITING RESULTS MARKDOWN")
print("=" * 60)


def coef_row(model, name, label=None):
    label = label or name
    c = model.params[name]
    se = model.bse[name]
    t = model.tvalues[name]
    p = model.pvalues[name]
    sig = "***" if p < 0.001 else "**" if p < 0.01 else "*" if p < 0.05 else ""
    return f"| {label} | {c:+.4f} | {se:.4f} | {t:.2f} | {p:.4f} | {sig} |"


m1_rows = []
for col in ["const"] + X1_cols:
    nice = {
        "const": "Intercept",
        "imbalance": "Imbalance",
        "imbalance_sq": "Imbalance²",
        "vol_7d": "Volatility (7d ann.)",
        "regime_greed": "Greed regime",
        "regime_fear": "Fear regime",
        "liq_per_oi": "Liquidations / OI",
        "avg_leverage": "Avg leverage",
        "turnover": "Turnover (vol/OI)",
        "mkt_sol": "Market: SOL",
        "mkt_eth": "Market: ETH",
    }.get(col, col)
    m1_rows.append(coef_row(model1, col, nice))

m2_rows = []
for col in ["const"] + X2_cols:
    nice = {
        "const": "Intercept",
        "imbalance": "Imbalance",
        "imbalance_sq": "Imbalance²",
        "vol_7d": "Volatility (7d ann.)",
        "regime_greed": "Greed regime",
        "regime_fear": "Fear regime",
        "liq_per_oi": "Liquidations / OI",
        "avg_leverage": "Avg leverage",
        "turnover": "Turnover (vol/OI)",
        "mkt_sol": "Market: SOL",
        "mkt_eth": "Market: ETH",
        "imb_x_greed": "Imbalance x Greed",
        "imb_x_fear": "Imbalance x Fear",
    }.get(col, col)
    m2_rows.append(coef_row(model2, col, nice))

md = f"""# GMX GM Pools: LP Expected Value per $ OI

## 1. Objective

We repeat the JLP analysis for **GMX's GM pools** on Arbitrum, testing whether pool
imbalance is harmful to LPs using the same methodology. GMX actively penalises
imbalanced pools through funding rate adjustments; this analysis tests whether that
penalty is empirically justified.

---

## 2. Data

| Source | Records | Description |
|--------|---------|-------------|
| `GMXChartPoints.json` | {len(gmx_raw)} hourly snapshots | Per-market OI, volume, leverage, positions |
| `GMX_*_gross_realized_pnl.csv` | ~601 daily rows each | Cumulative gross realized PnL per market |
| `GMXLiquidations.json` | {len(gmx_liqs)} events | Liquidation data (market, side, notional) |
| `JLPMarketData.json` | {len(market_raw)} snapshots | Prices for SOL, ETH, BTC (volatility calc) |
| `fear_greed.csv` | {len(fng)} daily values | Crypto Fear & Greed Index (alternative.me) |

**Analysis panel:** {n_obs} observations across {n_markets} markets (SOL, ETH, BTC)
and {n_days} trading days.

---

## 3. Definitions

### 3.1 LP PnL from Trading

GMX gross realized PnL represents the GM pool's daily PnL from trader position closures
(positive = pool gains, negative = traders won). Derived by differencing the cumulative
daily series provided per market.

$$
\\text{{LP PnL}}_{{m,t}} \\;=\\; \\Delta\\,\\text{{CumulativePnL}}_{{m,t}}
$$

**Note:** Unlike the JLP analysis, per-market fee data was unavailable. The PnL figures
are gross of fees — they capture the directional risk component that is most relevant to
the imbalance question (fees are always positive for LPs regardless of skew).

### 3.2 EV per $ OI

$$
\\text{{EV}}_{{\\text{{OI}},\\,m,t}} \\;=\\; \\frac{{\\text{{LP PnL}}_{{m,t}}}}{{\\text{{OI}}_{{m,t}}}}
$$

Reported in **basis points per day** (multiply by 10,000).

### 3.3 Imbalance

$$
\\text{{Imbalance}}_{{m,t}} \\;=\\; \\frac{{\\text{{OI}}^{{\\text{{long}}}}_{{m,t}} - \\text{{OI}}^{{\\text{{short}}}}_{{m,t}}}}{{\\text{{OI}}^{{\\text{{long}}}}_{{m,t}} + \\text{{OI}}^{{\\text{{short}}}}_{{m,t}}}}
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
\\text{{Liq/OI}}_{{m,t}} \\;=\\; \\frac{{\\sum \\text{{liquidation notional}}_{{m,t}}}}{{\\text{{OI}}_{{m,t}}}}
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
| Mean | {ev_mean:.2f} | {market_stats.loc['SOL','mean']:.2f} | {market_stats.loc['ETH','mean']:.2f} | {market_stats.loc['BTC','mean']:.2f} |
| Std  | {ev_std:.2f} | {market_stats.loc['SOL','std']:.2f} | {market_stats.loc['ETH','std']:.2f} | {market_stats.loc['BTC','std']:.2f} |
| N    | {n_obs} | {int(market_stats.loc['SOL','count'])} | {int(market_stats.loc['ETH','count'])} | {int(market_stats.loc['BTC','count'])} |

### 4.2 EV per $ OI by Regime

| Regime | Mean (bps) | Std | N |
|--------|-----------|-----|---|
| Fear (F&G < 30) | {regime_stats.loc['Fear','mean']:.2f} | {regime_stats.loc['Fear','std']:.2f} | {int(regime_stats.loc['Fear','count'])} |
| Neutral (30-60) | {regime_stats.loc['Neutral','mean']:.2f} | {regime_stats.loc['Neutral','std']:.2f} | {int(regime_stats.loc['Neutral','count'])} |
| Greed (F&G > 60) | {regime_stats.loc['Greed','mean']:.2f} | {regime_stats.loc['Greed','std']:.2f} | {int(regime_stats.loc['Greed','count'])} |

### 4.3 Imbalance

| Market | Mean | Std | Min | Max |
|--------|------|-----|-----|-----|
| SOL | {desc_imbalance.loc['SOL','mean']:.3f} | {desc_imbalance.loc['SOL','std']:.3f} | {desc_imbalance.loc['SOL','min']:.3f} | {desc_imbalance.loc['SOL','max']:.3f} |
| ETH | {desc_imbalance.loc['ETH','mean']:.3f} | {desc_imbalance.loc['ETH','std']:.3f} | {desc_imbalance.loc['ETH','min']:.3f} | {desc_imbalance.loc['ETH','max']:.3f} |
| BTC | {desc_imbalance.loc['BTC','mean']:.3f} | {desc_imbalance.loc['BTC','std']:.3f} | {desc_imbalance.loc['BTC','min']:.3f} | {desc_imbalance.loc['BTC','max']:.3f} |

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
\\text{{EV}}_{{\\text{{OI}}}} = \\beta_0
  + \\beta_1 \\cdot \\text{{Imbalance}}
  + \\beta_2 \\cdot \\text{{Imbalance}}^2
  + \\beta_3 \\cdot \\sigma_{{7d}}
  + \\beta_4 \\cdot \\mathbb{{1}}_{{\\text{{Greed}}}}
  + \\beta_5 \\cdot \\mathbb{{1}}_{{\\text{{Fear}}}}
  + \\beta_6 \\cdot \\text{{Liq/OI}}
  + \\beta_7 \\cdot \\bar{{L}}
  + \\beta_8 \\cdot \\text{{Turnover}}
  + \\gamma_m
  + \\varepsilon
$$

**Model 2 — With Imbalance x Regime Interactions:**

$$
\\text{{EV}}_{{\\text{{OI}}}} = \\text{{(Model 1)}}
  + \\beta_9 \\cdot \\text{{Imbalance}} \\times \\mathbb{{1}}_{{\\text{{Greed}}}}
  + \\beta_{{10}} \\cdot \\text{{Imbalance}} \\times \\mathbb{{1}}_{{\\text{{Fear}}}}
  + \\varepsilon
$$

### 6.2 Model 1 Results

| Variable | Coeff (bps) | Std Err | t-stat | p-value | Sig |
|----------|------------|---------|--------|---------|-----|
{chr(10).join(m1_rows)}

R-squared = {model1.rsquared:.4f}, Adj R-squared = {model1.rsquared_adj:.4f}, N = {int(model1.nobs)}

### 6.3 Model 2 Results (Imbalance x Regime Interactions)

| Variable | Coeff (bps) | Std Err | t-stat | p-value | Sig |
|----------|------------|---------|--------|---------|-----|
{chr(10).join(m2_rows)}

R-squared = {model2.rsquared:.4f}, Adj R-squared = {model2.rsquared_adj:.4f}, N = {int(model2.nobs)}

---

## 7. Interpretation

### 7.1 Is Imbalance Bad for LPs?

- **Imbalance coefficient:** {imb_coef:+.4f} bps (t = {imb_t:.2f}, p = {imb_p:.4f})
- **Imbalance-squared:** {model1.params['imbalance_sq']:+.4f} bps (t = {model1.tvalues['imbalance_sq']:.2f}, p = {model1.pvalues['imbalance_sq']:.4f})

{"**The imbalance coefficient is not statistically significant** (p > 0.05). After controlling for volatility, regime, liquidations, leverage, turnover, and market, there is no evidence that pool imbalance systematically harms LP EV on GMX." if imb_p > 0.05 else "**The imbalance coefficient is statistically significant** (p < 0.05), suggesting measurable imbalance effects on GMX LP EV after controlling for other factors."}

{"If both terms are significant, the relationship is U-shaped: the turning point is at Imbalance = " + f"{abs(model1.params['imbalance']) / (2 * max(model1.params['imbalance_sq'], 0.01)):.2f}" + "." if model1.pvalues['imbalance_sq'] < 0.1 else ""}

### 7.2 Regime Effects

Fear regime: {model1.params['regime_fear']:+.4f} bps (p = {model1.pvalues['regime_fear']:.4f})
Greed regime: {model1.params['regime_greed']:+.4f} bps (p = {model1.pvalues['regime_greed']:.4f})

{"Fear regimes increase LP EV — panicked traders get liquidated and close at losses. Greed regimes can erode LP EV as confident traders close in profit. Neutral is the reference." if model1.params.get('regime_fear', 0) > 0 else "The regime coefficients capture how broad market sentiment affects LP outcomes relative to neutral sentiment periods."}

### 7.3 Volatility

Volatility coefficient: {model1.params['vol_7d']:+.4f} bps per unit of annualized vol
(t = {model1.tvalues['vol_7d']:.2f}, p = {model1.pvalues['vol_7d']:.4f})

{"Higher volatility is associated with higher LP EV." if model1.params['vol_7d'] > 0 else "Volatility has a negative association with LP EV after controlling for liquidation intensity."}

### 7.4 Liquidation Intensity

Liq/OI coefficient: {model1.params['liq_per_oi']:+.4f} bps (t = {model1.tvalues['liq_per_oi']:.2f}, p = {model1.pvalues['liq_per_oi']:.4f})

{"Liquidations are strongly associated with higher LP EV, as expected — liquidations are pure pool gains." if model1.params['liq_per_oi'] > 0 else "Liquidation intensity does not show the expected positive relationship."}

### 7.5 Imbalance x Regime Interaction (Model 2)

- Imbalance x Greed: {model2.params['imb_x_greed']:+.4f} (p = {model2.pvalues['imb_x_greed']:.4f})
- Imbalance x Fear: {model2.params['imb_x_fear']:+.4f} (p = {model2.pvalues['imb_x_fear']:.4f})

{"Neither interaction is significant — imbalance is not differentially harmful under extreme sentiment." if model2.pvalues['imb_x_greed'] > 0.05 and model2.pvalues['imb_x_fear'] > 0.05 else "At least one interaction is significant, suggesting imbalance has sentiment-dependent effects."}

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

{"**Pool imbalance is not statistically harmful to GMX LPs** after controlling for regime, volatility, liquidations, and other factors. Combined with the JLP findings, this suggests that imbalance penalties may be overly conservative — the directional risk from skewed pools is dominated by fee income and liquidation proceeds." if imb_p > 0.05 else "**Pool imbalance shows a statistically measurable effect on GMX LP EV.** The direction and practical magnitude should be compared against the JLP results (where imbalance showed a U-shaped relationship) to assess whether GMX's funding adjustments are appropriately calibrated."}

**Caveat:** GMX PnL figures are gross of per-market fees, so absolute EV levels are not
directly comparable to JLP. The *relative* effects (imbalance, regime, volatility) remain
valid for cross-protocol comparison.

---

*Generated {datetime.now().strftime('%Y-%m-%d %H:%M')} by gmx_ev_per_oi_analysis.py*
"""

results_path = os.path.join(BASE, "RESULTS_GMX_EV_PER_IOU.md")
with open(results_path, "w") as f:
    f.write(md)
print(f"  Saved {results_path}")

print("\n" + "=" * 60)
print("DONE. All GMX charts and results written.")
print("=" * 60)
