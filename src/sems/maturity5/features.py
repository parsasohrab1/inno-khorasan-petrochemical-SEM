"""Feature engineering for public industrial / appliances energy series."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

STEEL_TARGET = "Usage_kWh"
STEEL_CO2 = "CO2(tCO2)"


def load_steel(csv_path: str | Path) -> pd.DataFrame:
    df = pd.read_csv(Path(csv_path))
    df["timestamp"] = pd.to_datetime(df["date"], dayfirst=True)
    df = df.sort_values("timestamp").reset_index(drop=True)
    df["hour"] = df["timestamp"].dt.hour
    df["minute"] = df["timestamp"].dt.minute
    df["dayofweek"] = df["timestamp"].dt.dayofweek
    df["month"] = df["timestamp"].dt.month
    df["is_weekend"] = (df["WeekStatus"] == "Weekend").astype(int)
    # One-hot load type for forecasting; keep categorical for policy constraints.
    load_map = {"Light_Load": 0, "Medium_Load": 1, "Maximum_Load": 2}
    df["load_ord"] = df["Load_Type"].map(load_map).astype(int)
    for name in ("Light_Load", "Medium_Load", "Maximum_Load"):
        df[f"lt_{name}"] = (df["Load_Type"] == name).astype(int)
    return df


def load_appliances(csv_path: str | Path) -> pd.DataFrame:
    df = pd.read_csv(Path(csv_path))
    df["timestamp"] = pd.to_datetime(df["date"])
    df = df.sort_values("timestamp").reset_index(drop=True)
    df["hour"] = df["timestamp"].dt.hour
    df["minute"] = df["timestamp"].dt.minute
    df["dayofweek"] = df["timestamp"].dt.dayofweek
    df["month"] = df["timestamp"].dt.month
    df["is_weekend"] = (df["dayofweek"] >= 5).astype(int)
    df["Usage_kWh"] = df["Appliances"].astype(float) / 1000.0  # Wh→kWh proxy scale
    # No industrial CO2; synthetic intensity proxy from outdoor temp for transfer study only.
    # Marked as proxy — never presented as measured plant CO2.
    t = df["T_out"].astype(float)
    df["CO2_proxy"] = (0.00035 * df["Appliances"].astype(float) * (1.0 + 0.01 * (20 - t).clip(-10, 20))).astype(float)
    return df


def add_lag_features(df: pd.DataFrame, target: str, lags: list[int], roll_windows: list[int]) -> pd.DataFrame:
    out = df.copy()
    for lag in lags:
        out[f"{target}_lag{lag}"] = out[target].shift(lag)
    for w in roll_windows:
        out[f"{target}_rollmean{w}"] = out[target].shift(1).rolling(w).mean()
        out[f"{target}_rollstd{w}"] = out[target].shift(1).rolling(w).std()
    return out


def temporal_splits(
    n: int,
    train_frac: float = 0.70,
    val_frac: float = 0.15,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    n_train = int(n * train_frac)
    n_val = int(n * val_frac)
    idx = np.arange(n)
    train = idx[:n_train]
    val = idx[n_train : n_train + n_val]
    test = idx[n_train + n_val :]
    return train, val, test


def steel_feature_columns(df: pd.DataFrame) -> list[str]:
    base = [
        "hour",
        "minute",
        "dayofweek",
        "month",
        "is_weekend",
        "NSM",
        "load_ord",
        "lt_Light_Load",
        "lt_Medium_Load",
        "lt_Maximum_Load",
        "Lagging_Current_Reactive.Power_kVarh",
        "Leading_Current_Reactive_Power_kVarh",
        "Lagging_Current_Power_Factor",
        "Leading_Current_Power_Factor",
    ]
    lags = [c for c in df.columns if c.startswith(f"{STEEL_TARGET}_lag") or c.startswith(f"{STEEL_TARGET}_roll")]
    co2_lags = [c for c in df.columns if c.startswith(f"{STEEL_CO2}_lag") or c.startswith(f"{STEEL_CO2}_roll")]
    return base + lags + co2_lags


def appliances_feature_columns(df: pd.DataFrame) -> list[str]:
    base = [
        "hour",
        "minute",
        "dayofweek",
        "month",
        "is_weekend",
        "lights",
        "T_out",
        "RH_out",
        "Windspeed",
        "Tdewpoint",
    ]
    lags = [c for c in df.columns if c.startswith("Usage_kWh_lag") or c.startswith("Usage_kWh_roll")]
    return base + lags
