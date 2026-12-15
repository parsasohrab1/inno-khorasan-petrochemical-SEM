#!/usr/bin/env python3
"""One-command maturity level 5 public-data validation for Khorasan SEM.

Usage (from repo root, after `pip install -e .` and maturity5 deps):

    python scripts/run_maturity5.py

Writes reports/maturity5/results.json, data_manifest.json, and figures/.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Khorasan SEM maturity level 5 pipeline")
    parser.add_argument(
        "--root",
        type=Path,
        default=ROOT,
        help="Repository root (default: parent of scripts/)",
    )
    args = parser.parse_args()

    from sems.maturity5.pipeline import run_pipeline

    results = run_pipeline(args.root)
    print(json.dumps(
        {
            "maturity_level": results["maturity_level"],
            "primary_mae": results["forecast_heldout_usage_kwh"]["hist_gradient_boosting"]["mae"],
            "q_energy_reduction_pct": results["offline_policy_test"]["tabular_q_curtail"]["savings_vs_baseline"][
                "energy_reduction_pct"
            ],
            "external_hgb_mae": results["external_validation"]["hist_gradient_boosting"]["mae"],
            "results_path": str(args.root / "reports" / "maturity5" / "results.json"),
        },
        indent=2,
    ))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
