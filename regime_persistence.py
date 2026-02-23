"""
regime_persistence.py

Computes regime persistence (spell length) statistics per market,
split into first-half and second-half of the sample.

A "spell" is a consecutive run of the same regime (Bull/Sideways/Bear)
for a given market. Persistence = number of days in that spell.
"""

import json
import os
import warnings

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

warnings.filterwarnings("ignore")

BASE = "/Users/zk50/AMMPools"
CHAIN_HIST = os.path.join(BASE, "jupiterChainHistory.json")
MARKET_DATA = os.path.join(BASE, "JLPMarketData.json")
CHARTS = os.path.join(BASE, "charts")
os.makedirs(CHARTS, exist_ok=True)

sns.set_theme(style="whitegrid", palette="husl", font_scale=1.1)
sns.set_context("notebook", rc={"grid.linewidth": 0.6, "axes.linewidth": 1.2})
PAL = sns.color_palette("husl", 8)
MARKET_COLORS = {"SOL": PAL[0], "WETH": PAL[2], "WBTC": PAL[4]}

# ---------------------------------------------------------------
# 1. Load data and build regime panel (same logic as main script)
# ---------------------------------------------------------------
print("Loading data ...")
with open(CHAIN_HIST) as f:
    chain_raw = json.load(f)

with open(MARKET_DATA) as f:
    market_raw = json.load(f)

# Build market-day rows (just need date + market)
rows = []
for day in chain_raw:
    date = pd.Timestamp(day["timestamp"]["$date"][:10])
    for mkt in day.get("markets", []):
        token = mkt.get("indexToken", "")
        if token in ("SOL", "WETH", "WBTC"):
            rows.append({"date": date, "market": token})

panel = pd.DataFrame(rows).sort_values(["market", "date"]).reset_index(drop=True)

# Daily prices for regime
price_rows = []
for rec in market_raw:
    sym = rec.get("symbol", "")
    if sym not in ("SOL", "WETH", "WBTC"):
        continue
    dstr = rec.get("date", {}).get("$date", "")[:10]
    p = rec.get("priceUSD")
    if dstr and p:
        price_rows.append({"date": pd.Timestamp(dstr), "market": sym, "price": p})

prices = pd.DataFrame(price_rows)
daily_p = prices.groupby(["date", "market"])["price"].mean().reset_index()
daily_p.sort_values(["market", "date"], inplace=True)

for mkt in ("SOL", "WETH", "WBTC"):
    mask = daily_p["market"] == mkt
    sub = daily_p.loc[mask].copy()
    sub["ret_7d"] = sub["price"].pct_change(7)
    daily_p.loc[mask, "ret_7d"] = sub["ret_7d"].values

panel = panel.merge(daily_p[["date", "market", "ret_7d"]], on=["date", "market"], how="left")


def regime(r):
    if pd.isna(r):
        return np.nan
    if r > 0.05:
        return "Bull"
    elif r < -0.05:
        return "Bear"
    return "Sideways"


panel["regime"] = panel["ret_7d"].apply(regime)
panel = panel.dropna(subset=["regime"]).reset_index(drop=True)

print(f"Panel: {len(panel)} rows, {panel['date'].min().date()} -> {panel['date'].max().date()}")

# ---------------------------------------------------------------
# 2. Identify spells (consecutive runs of the same regime)
# ---------------------------------------------------------------

def get_spells(df):
    """Return a DataFrame of spells: regime, start date, end date, length."""
    df = df.sort_values("date").reset_index(drop=True)
    spells = []
    if len(df) == 0:
        return pd.DataFrame(columns=["regime", "start", "end", "length"])
    prev_regime = df.loc[0, "regime"]
    start = df.loc[0, "date"]
    for i in range(1, len(df)):
        cur = df.loc[i, "regime"]
        if cur != prev_regime:
            spells.append({
                "regime": prev_regime,
                "start": start,
                "end": df.loc[i - 1, "date"],
                "length": (df.loc[i - 1, "date"] - start).days + 1,
            })
            prev_regime = cur
            start = df.loc[i, "date"]
    # last spell
    spells.append({
        "regime": prev_regime,
        "start": start,
        "end": df.iloc[-1]["date"],
        "length": (df.iloc[-1]["date"] - start).days + 1,
    })
    return pd.DataFrame(spells)


# ---------------------------------------------------------------
# 3. Compute persistence stats, split Before / After midpoint
# ---------------------------------------------------------------
midpoint = panel["date"].min() + (panel["date"].max() - panel["date"].min()) / 2
midpoint_str = midpoint.strftime("%Y-%m-%d")
print(f"Sample midpoint: {midpoint_str}")

results = []
all_spells = []

for mkt in ("SOL", "WETH", "WBTC"):
    sub = panel[panel["market"] == mkt]
    spells = get_spells(sub)
    spells["market"] = mkt
    all_spells.append(spells)

    # Split: assign each spell to before/after based on its START date
    before = spells[spells["start"] < midpoint]
    after = spells[spells["start"] >= midpoint]

    results.append({
        "Market": mkt,
        "Avg Persistence (Before)": before["length"].mean() if len(before) > 0 else np.nan,
        "Median Persistence (Before)": before["length"].median() if len(before) > 0 else np.nan,
        "Spells Before": len(before),
        "Avg Persistence (After)": after["length"].mean() if len(after) > 0 else np.nan,
        "Median Persistence (After)": after["length"].median() if len(after) > 0 else np.nan,
        "Spells After": len(after),
    })

result_df = pd.DataFrame(results)
all_spells_df = pd.concat(all_spells, ignore_index=True)

print(f"\n{'='*80}")
print(f"REGIME PERSISTENCE  (split at {midpoint_str})")
print(f"{'='*80}\n")
print(result_df.to_string(index=False, float_format="%.1f"))

# Also break down by regime within each market
print(f"\n{'='*80}")
print("PERSISTENCE BY MARKET × REGIME")
print(f"{'='*80}\n")

detail_rows = []
for mkt in ("SOL", "WETH", "WBTC"):
    sp = all_spells_df[all_spells_df["market"] == mkt]
    for reg in ("Bear", "Sideways", "Bull"):
        before = sp[(sp["regime"] == reg) & (sp["start"] < midpoint)]
        after = sp[(sp["regime"] == reg) & (sp["start"] >= midpoint)]
        detail_rows.append({
            "Market": mkt, "Regime": reg,
            "Avg (Before)": before["length"].mean() if len(before) > 0 else np.nan,
            "Med (Before)": before["length"].median() if len(before) > 0 else np.nan,
            "N (Before)": len(before),
            "Avg (After)": after["length"].mean() if len(after) > 0 else np.nan,
            "Med (After)": after["length"].median() if len(after) > 0 else np.nan,
            "N (After)": len(after),
        })

detail_df = pd.DataFrame(detail_rows)
print(detail_df.to_string(index=False, float_format="%.1f"))

# ---------------------------------------------------------------
# 4. Chart: Spell length distributions Before vs After
# ---------------------------------------------------------------
all_spells_df["period"] = np.where(
    all_spells_df["start"] < midpoint, "Before", "After")

fig, axes = plt.subplots(1, 3, figsize=(15, 5), sharey=True)
for i, mkt in enumerate(("SOL", "WETH", "WBTC")):
    ax = axes[i]
    sub = all_spells_df[all_spells_df["market"] == mkt]
    sns.boxplot(data=sub, x="period", y="length", order=["Before", "After"],
                palette=["#88CCEE", "#CC6677"], showfliers=False, ax=ax)
    # overlay individual spell dots
    sns.stripplot(data=sub, x="period", y="length", order=["Before", "After"],
                  color="black", alpha=0.3, size=4, jitter=True, ax=ax)
    ax.set_title(mkt, fontsize=13, fontweight="bold")
    ax.set_xlabel("")
    if i == 0:
        ax.set_ylabel("Spell Length (days)")
    else:
        ax.set_ylabel("")

fig.suptitle(f"Regime Spell Persistence: Before vs After {midpoint_str}",
             fontsize=14, fontweight="bold", y=1.02)
fig.tight_layout()
fig.savefig(os.path.join(CHARTS, "regime_persistence.png"), dpi=150, bbox_inches="tight")
plt.close(fig)
print(f"\nSaved charts/regime_persistence.png")

# ---------------------------------------------------------------
# 5. Chart: Regime spell timeline (Gantt-style)
# ---------------------------------------------------------------
REGIME_COLORS = {"Bear": "#CC6677", "Sideways": "#DDCC77", "Bull": "#88CCEE"}
fig, axes = plt.subplots(3, 1, figsize=(14, 6), sharex=True)
for i, mkt in enumerate(("SOL", "WETH", "WBTC")):
    ax = axes[i]
    sp = all_spells_df[all_spells_df["market"] == mkt]
    for _, row in sp.iterrows():
        ax.barh(0, width=(row["end"] - row["start"]).days + 1,
                left=row["start"], height=0.6,
                color=REGIME_COLORS[row["regime"]], edgecolor="white", linewidth=0.5)
    ax.set_yticks([0])
    ax.set_yticklabels([mkt], fontsize=12, fontweight="bold")
    ax.set_ylim(-0.5, 0.5)
    ax.axvline(midpoint, color="black", ls="--", lw=1.2, alpha=0.7)
    if i == 0:
        # legend
        from matplotlib.patches import Patch
        handles = [Patch(color=REGIME_COLORS[r], label=r) for r in ("Bear", "Sideways", "Bull")]
        ax.legend(handles=handles, loc="upper right", frameon=True, fontsize=9, ncol=3)

axes[0].set_title("Regime Timeline by Market", fontsize=14, fontweight="bold")
axes[-1].set_xlabel("")
fig.tight_layout()
fig.savefig(os.path.join(CHARTS, "regime_timeline.png"), dpi=150, bbox_inches="tight")
plt.close(fig)
print("Saved charts/regime_timeline.png")

# ---------------------------------------------------------------
# 6. Output markdown table
# ---------------------------------------------------------------
md_lines = []
md_lines.append(f"\n## Regime Persistence Analysis (split at {midpoint_str})\n")
md_lines.append("A **spell** is a consecutive run of the same regime (Bull / Sideways / Bear) "
                 "for a given market. **Persistence** is the spell length in days.\n")

md_lines.append("### All Regimes Combined\n")
md_lines.append("| Market | Avg Persistence (Before) | Median Persistence (Before) | Spells Before "
                 "| Avg Persistence (After) | Median Persistence (After) | Spells After |")
md_lines.append("|--------|--------------------------|-----------------------------|--------------"
                 "|-------------------------|----------------------------|-------------|")
for _, r in result_df.iterrows():
    md_lines.append(
        f"| {r['Market']} | {r['Avg Persistence (Before)']:.1f} | "
        f"{r['Median Persistence (Before)']:.1f} | {int(r['Spells Before'])} | "
        f"{r['Avg Persistence (After)']:.1f} | "
        f"{r['Median Persistence (After)']:.1f} | {int(r['Spells After'])} |"
    )

md_lines.append("\n### By Market × Regime\n")
md_lines.append("| Market | Regime | Avg (Before) | Med (Before) | N (Before) "
                 "| Avg (After) | Med (After) | N (After) |")
md_lines.append("|--------|--------|-------------|-------------|----------"
                 "|------------|------------|----------|")
for _, r in detail_df.iterrows():
    avg_b = f"{r['Avg (Before)']:.1f}" if not pd.isna(r['Avg (Before)']) else "—"
    med_b = f"{r['Med (Before)']:.1f}" if not pd.isna(r['Med (Before)']) else "—"
    avg_a = f"{r['Avg (After)']:.1f}" if not pd.isna(r['Avg (After)']) else "—"
    med_a = f"{r['Med (After)']:.1f}" if not pd.isna(r['Med (After)']) else "—"
    md_lines.append(
        f"| {r['Market']} | {r['Regime']} | {avg_b} | {med_b} | {int(r['N (Before)'])} "
        f"| {avg_a} | {med_a} | {int(r['N (After)'])} |"
    )

md_lines.append("\n### Charts\n")
md_lines.append("![Regime Persistence](charts/regime_persistence.png)\n")
md_lines.append("![Regime Timeline](charts/regime_timeline.png)\n")

md_text = "\n".join(md_lines)
print(md_text)

# Append to RESULTS_EV_PER_IOU.md (before the final "Generated" line)
results_path = os.path.join(BASE, "RESULTS_EV_PER_IOU.md")
with open(results_path, "r") as f:
    existing = f.read()

# Insert before the "---\n\n*Generated" footer
insert_marker = "\n---\n\n*Generated"
if insert_marker in existing:
    parts = existing.split(insert_marker, 1)
    updated = parts[0] + "\n---\n" + md_text + "\n---\n\n*Generated" + parts[1]
else:
    updated = existing + "\n" + md_text

with open(results_path, "w") as f:
    f.write(updated)
print(f"\nAppended persistence table to {results_path}")
print("Done.")
