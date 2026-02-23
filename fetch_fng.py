"""Fetch Fear & Greed Index and save as CSV for the analysis."""
import json, csv, os
from datetime import datetime
from urllib.request import urlopen

url = "https://api.alternative.me/fng/?limit=400&format=json"
print("Fetching Fear & Greed data ...")
resp = urlopen(url)
data = json.loads(resp.read().decode())["data"]

out = os.path.join("/Users/zk50/AMMPools", "fear_greed.csv")
with open(out, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["date", "fng_value", "fng_class"])
    for d in data:
        dt = datetime.utcfromtimestamp(int(d["timestamp"])).strftime("%Y-%m-%d")
        w.writerow([dt, int(d["value"]), d["value_classification"]])

print(f"Saved {len(data)} rows to {out}")
