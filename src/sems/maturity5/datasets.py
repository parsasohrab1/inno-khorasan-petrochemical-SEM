"""Public dataset download, checksum verification, and licence metadata."""

from __future__ import annotations

import hashlib
import json
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import urlretrieve

DATASETS = {
    "uci_steel_industry": {
        "name": "Steel Industry Energy Consumption Dataset",
        "uci_id": 851,
        "url": "https://archive.ics.uci.edu/static/public/851/steel+industry+energy+consumption.zip",
        "page": "https://archive.ics.uci.edu/dataset/851/steel+industry+energy+consumption",
        "licence": "Creative Commons Attribution 4.0 International (CC BY 4.0)",
        "zip_name": "steel_industry.zip",
        "csv_name": "Steel_industry_data.csv",
        "sha256_zip": "d82d28b33780ff1582507fcf08ae764ff648af459d58234370c551e62aadeaef",
        "role": "primary",
        "citation": (
            "Sathishkumar V E, Changsun Shin, Yongyun Cho. "
            "Steel Industry Energy Consumption Dataset. UCI Machine Learning Repository, 2021. "
            "https://doi.org/10.24432/C52G8C"
        ),
        "doi": "10.24432/C52G8C",
    },
    "uci_appliances_energy": {
        "name": "Appliances Energy Prediction",
        "uci_id": 374,
        "url": "https://archive.ics.uci.edu/static/public/374/appliances+energy+prediction.zip",
        "page": "https://archive.ics.uci.edu/dataset/374/appliances+energy+prediction",
        "licence": "Creative Commons Attribution 4.0 International (CC BY 4.0)",
        "zip_name": "appliances_energy.zip",
        "csv_name": "energydata_complete.csv",
        "sha256_zip": "2fccf354445d886e7917620b0195db1f3e3e34d5a067a93b844694a4c561255a",
        "role": "external",
        "citation": (
            "Candanedo, Luis. Appliances Energy Prediction. "
            "UCI Machine Learning Repository, 2017. https://doi.org/10.24432/C5VT59"
        ),
        "doi": "10.24432/C5VT59",
    },
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def ensure_dataset(key: str, raw_dir: Path, *, force: bool = False) -> dict:
    """Download (if needed), verify checksum, unzip, and return provenance dict."""
    meta = DATASETS[key]
    raw_dir.mkdir(parents=True, exist_ok=True)
    zip_path = raw_dir / meta["zip_name"]
    csv_path = raw_dir / meta["csv_name"]

    downloaded = False
    if force or not zip_path.exists():
        urlretrieve(meta["url"], zip_path)
        downloaded = True

    digest = sha256_file(zip_path)
    expected = meta["sha256_zip"]
    if digest != expected:
        raise RuntimeError(
            f"Checksum mismatch for {key}: got {digest}, expected {expected}"
        )

    if force or not csv_path.exists():
        with zipfile.ZipFile(zip_path) as zf:
            zf.extract(meta["csv_name"], path=raw_dir)

    return {
        **meta,
        "local_zip": str(zip_path),
        "local_csv": str(csv_path),
        "sha256_verified": digest,
        "downloaded_this_run": downloaded,
        "accessed_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }


def write_data_manifest(records: list[dict], out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "datasets": records,
    }
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
