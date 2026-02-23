"""
Chart: Perp position PnL and pool balance over time.
- PnL: open at 0 → -$10k → +$20k → close at +$15k
- Pool balance: $1m until close, then -$15k to $985k
"""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import seaborn as sns
from datetime import datetime

# Seaborn style: clean and modern
sns.set_theme(style="whitegrid", palette="husl", font_scale=1.1)
sns.set_context("notebook", rc={"grid.linewidth": 0.6, "axes.linewidth": 1.2})

# Time points (open, mark 1, mark 2, close)
t0 = datetime(2025, 2, 10, 9, 0)
t1 = datetime(2025, 2, 10, 12, 0)
t2 = datetime(2025, 2, 10, 15, 0)
t3 = datetime(2025, 2, 10, 18, 0)

times = [t0, t1, t2, t3]
pnl = [0, -10_000, 20_000, 15_000]  # USD
pool_balance = [1_000_000, 1_000_000, 1_000_000, 985_000]  # USD

fig, ax1 = plt.subplots(figsize=(10, 5.5))

# Left y-axis: Position PnL
color_pnl = sns.color_palette("husl", 8)[0]  # blue-ish
ax1.set_xlabel("Time", fontsize=12)
ax1.set_ylabel("Position PnL ($)", fontsize=12, color=color_pnl)
(line1,) = ax1.plot(
    times, pnl, color=color_pnl, linewidth=2.5, marker="o", markersize=10,
    markeredgecolor="white", markeredgewidth=2, label="Position PnL"
)
ax1.axhline(0, color="gray", linestyle="--", alpha=0.5, linewidth=1)
ax1.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, p: f"${x:,.0f}"))
ax1.tick_params(axis="y", labelcolor=color_pnl)
ax1.set_ylim(bottom=min(pnl) - 2000, top=max(pnl) + 3000)

# Right y-axis: Pool balance
ax2 = ax1.twinx()
color_pool = sns.color_palette("husl", 8)[2]  # green-ish
ax2.set_ylabel("Pool balance ($)", fontsize=12, color=color_pool)
(line2,) = ax2.plot(
    times, pool_balance, color=color_pool, linewidth=2.5, marker="s", markersize=10,
    markeredgecolor="white", markeredgewidth=2, label="Pool balance"
)
ax2.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, p: f"${x:,.0f}"))
ax2.tick_params(axis="y", labelcolor=color_pool)
# Keep pool scale tight so the drop is visible
ax2.set_ylim(bottom=980_000, top=1_005_000)

# Shared x-axis formatting
ax1.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
ax1.xaxis.set_major_locator(mdates.HourLocator(interval=3))
fig.autofmt_xdate(rotation=0)

# Single legend for both lines
lines = [line1, line2]
labels = [l.get_label() for l in lines]
ax1.legend(lines, labels, loc="upper left", frameon=True, fancybox=True, shadow=True)

plt.title("Perp position PnL & pool balance over time", fontsize=14, fontweight="bold", pad=12)
fig.tight_layout()
plt.savefig("/Users/zk50/AMMPools/charts/realized_pnl.png", dpi=150, bbox_inches="tight")
plt.close()
print("Saved charts/realized_pnl.png")
