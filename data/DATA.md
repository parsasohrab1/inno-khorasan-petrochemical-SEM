# Public datasets for maturity level 5

Raw files under `data/raw/` are **gitignored**. Download and verify with:

```bash
python scripts/run_maturity5.py
```

## Primary — UCI Steel Industry Energy Consumption (ID 851)

| Field | Value |
|---|---|
| URL | https://archive.ics.uci.edu/static/public/851/steel+industry+energy+consumption.zip |
| Page | https://archive.ics.uci.edu/dataset/851/steel+industry+energy+consumption |
| DOI | 10.24432/C5NZ4F |
| Licence | CC BY 4.0 |
| ZIP SHA-256 | `d82d28b33780ff1582507fcf08ae764ff648af459d58234370c551e62aadeaef` |
| CSV | `Steel_industry_data.csv` (35,040 rows, 15-min industrial energy + CO₂) |

## External — UCI Appliances Energy Prediction (ID 374)

| Field | Value |
|---|---|
| URL | https://archive.ics.uci.edu/static/public/374/appliances+energy+prediction.zip |
| Page | https://archive.ics.uci.edu/dataset/374/appliances+energy+prediction |
| DOI | 10.24432/C5VT59 |
| Licence | CC BY 4.0 |
| ZIP SHA-256 | `2fccf354445d886e7917620b0195db1f3e3e34d5a067a93b844694a4c561255a` |
| CSV | `energydata_complete.csv` |

Provenance for each run is also written to `reports/maturity5/data_manifest.json`.
