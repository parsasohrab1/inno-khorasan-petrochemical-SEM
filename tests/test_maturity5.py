"""Tests for maturity level 5 public-data helpers (no network in unit tests)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from sems.maturity5.datasets import DATASETS, sha256_file
from sems.maturity5.features import add_lag_features, load_steel, temporal_splits
from sems.maturity5.forecast import bootstrap_mae_ci, persistence_predict, score
from sems.maturity5.policy import always_baseline, relative_savings, rule_based_curtail


RAW = Path(__file__).resolve().parents[1] / "data" / "raw" / "Steel_industry_data.csv"


@pytest.mark.skipif(not RAW.exists(), reason="Steel CSV not downloaded in this environment")
def test_steel_load_and_splits():
    df = load_steel(RAW)
    assert len(df) == 35040
    assert "Usage_kWh" in df.columns
    train, val, test = temporal_splits(len(df))
    assert len(train) + len(val) + len(test) == len(df)
    assert train.max() < val.min() < test.min() or (train.max() < val.min() and val.max() < test.min())


def test_persistence_and_bootstrap():
    y = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
    pred = persistence_predict(y, 1)
    fr = score("p", y[1:], pred[1:])
    assert fr.mae >= 0
    ci = bootstrap_mae_ci(y, pred, n_boot=50, seed=0)
    assert ci["mae_ci95_low"] <= ci["mae_point"] <= ci["mae_ci95_high"]


def test_policy_constraint_no_curtail_on_max_load():
    usage = np.array([10.0, 10.0, 10.0])
    co2 = np.array([0.1, 0.1, 0.1])
    load_ord = np.array([2, 2, 2])  # Maximum_Load only
    pred = np.array([100.0, 100.0, 100.0])
    base = always_baseline(usage, co2)
    rule = rule_based_curtail(usage, co2, load_ord, pred, usage_threshold=1.0, curtail_frac=0.5)
    assert rule.curtail_steps == 0.0
    sav = relative_savings(base, rule)
    assert abs(sav["energy_reduction_pct"]) < 1e-9


def test_dataset_manifest_checksums_documented():
    assert "uci_steel_industry" in DATASETS
    assert len(DATASETS["uci_steel_industry"]["sha256_zip"]) == 64


@pytest.mark.skipif(not RAW.exists(), reason="Steel CSV not downloaded")
def test_lag_features_drop_na():
    df = load_steel(RAW)
    out = add_lag_features(df, "Usage_kWh", lags=[1, 4], roll_windows=[4])
    assert out["Usage_kWh_lag1"].isna().sum() >= 1
    assert out.dropna().shape[0] < len(out)


@pytest.mark.skipif(
    not (Path(__file__).resolve().parents[1] / "data" / "raw" / "steel_industry.zip").exists(),
    reason="zip missing",
)
def test_zip_checksum_matches_manifest():
    z = Path(__file__).resolve().parents[1] / "data" / "raw" / "steel_industry.zip"
    assert sha256_file(z) == DATASETS["uci_steel_industry"]["sha256_zip"]
