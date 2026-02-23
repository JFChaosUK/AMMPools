"""
Filter GMXChartPoints.json — keeps only ETH, SOL, BTC markets.
Handles the file even if the trailing ] is missing.
"""
import json, os

KEEP = {
    "0x70d95587d40a2caf56bd97485ab3eec10bee6336",  # ETH
    "0x09400d9db990d5ed3f35d7be61dfaeb900af03c9",  # SOL
    "0x47c031236e19d024b42f8ae6780e44a573170703",  # BTC
}

src = "/Users/zk50/AMMPools/GMXChartPoints.json"
dst = "/Users/zk50/AMMPools/GMXChartPoints_filtered.json"

print("Reading file ...")
with open(src, "r") as f:
    raw = f.read()

# Fix: ensure file ends with ]
raw = raw.rstrip()
if not raw.endswith("]"):
    # Remove trailing comma if present, then close array
    raw = raw.rstrip(",") + "\n]"
    print("  Fixed: appended missing closing bracket.")

print("Parsing JSON ...")
data = json.loads(raw)
del raw  # free memory
print(f"  Loaded {len(data)} records.")

print("Filtering markets ...")
removed_total = 0
for rec in data:
    markets = rec.get("markets", [])
    before = len(markets)
    rec["markets"] = [m for m in markets if m.get("marketId") in KEEP]
    removed_total += before - len(rec["markets"])

print(f"  Removed {removed_total} market entries.")
print(f"Writing to {dst} ...")

with open(dst, "w") as f:
    json.dump(data, f)

size_mb = os.path.getsize(dst) / 1e6
print(f"Done. Output: {size_mb:.1f} MB ({len(data)} records)")
