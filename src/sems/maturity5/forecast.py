"""Forecast baselines and gradient-boosted models for energy / CO2."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error


@dataclass
class ForecastResult:
    name: str
    mae: float
    rmse: float
    mape: float
    n: int
    y_true: np.ndarray
    y_pred: np.ndarray


def _mape(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    mask = np.abs(y_true) > 1e-8
    if mask.sum() == 0:
        return float("nan")
    return float(np.mean(np.abs((y_true[mask] - y_pred[mask]) / y_true[mask])) * 100.0)


def score(name: str, y_true: np.ndarray, y_pred: np.ndarray) -> ForecastResult:
    return ForecastResult(
        name=name,
        mae=float(mean_absolute_error(y_true, y_pred)),
        rmse=float(np.sqrt(mean_squared_error(y_true, y_pred))),
        mape=_mape(y_true, y_pred),
        n=int(len(y_true)),
        y_true=y_true,
        y_pred=y_pred,
    )


def persistence_predict(y: np.ndarray, lag: int = 1) -> np.ndarray:
    pred = np.roll(y, lag)
    pred[:lag] = y[:lag]
    return pred


def seasonal_naive_predict(y: np.ndarray, season: int = 96) -> np.ndarray:
    """15-min sampling → 96 steps ≈ 1 day."""
    pred = np.empty_like(y)
    for i in range(len(y)):
        pred[i] = y[i - season] if i >= season else y[0]
    return pred


def fit_ridge(X_train, y_train, X_test) -> np.ndarray:
    model = Ridge(alpha=1.0)
    model.fit(X_train, y_train)
    return model.predict(X_test)


def fit_hgb(X_train, y_train, X_test, *, max_depth: int = 6) -> tuple[np.ndarray, HistGradientBoostingRegressor]:
    model = HistGradientBoostingRegressor(
        max_depth=max_depth,
        learning_rate=0.08,
        max_iter=200,
        random_state=42,
    )
    model.fit(X_train, y_train)
    return model.predict(X_test), model


def bootstrap_mae_ci(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    *,
    n_boot: int = 500,
    seed: int = 42,
    alpha: float = 0.05,
) -> dict:
    rng = np.random.default_rng(seed)
    n = len(y_true)
    abs_err = np.abs(y_true - y_pred)
    stats = []
    for _ in range(n_boot):
        idx = rng.integers(0, n, size=n)
        stats.append(float(abs_err[idx].mean()))
    lo = float(np.quantile(stats, alpha / 2))
    hi = float(np.quantile(stats, 1 - alpha / 2))
    return {
        "mae_point": float(abs_err.mean()),
        "mae_ci95_low": lo,
        "mae_ci95_high": hi,
        "n_boot": n_boot,
    }
