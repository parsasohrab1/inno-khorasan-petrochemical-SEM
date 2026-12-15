"""Figure generation from real evaluation arrays (no fabricated plots)."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np


def fig_forecast_parity(y_true, y_pred, title: str, out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(5.2, 5.0), dpi=150)
    ax.scatter(y_true, y_pred, s=6, alpha=0.25, c="#1f4e79", linewidths=0)
    lims = [min(y_true.min(), y_pred.min()), max(y_true.max(), y_pred.max())]
    ax.plot(lims, lims, "--", c="#b85c38", lw=1.2, label="ideal")
    ax.set_xlabel("Observed Usage_kWh")
    ax.set_ylabel("Predicted Usage_kWh")
    ax.set_title(title)
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def fig_forecast_timeseries(timestamps, y_true, y_pred, title: str, out_path: Path, n_show: int = 96 * 3) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(8.5, 3.6), dpi=150)
    ax.plot(timestamps[:n_show], y_true[:n_show], label="observed", color="#1f4e79", lw=1.0)
    ax.plot(timestamps[:n_show], y_pred[:n_show], label="HGB forecast", color="#b85c38", lw=1.0, alpha=0.9)
    ax.set_ylabel("Usage_kWh")
    ax.set_title(title)
    ax.legend(frameon=False)
    fig.autofmt_xdate()
    fig.tight_layout()
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def fig_policy_bars(metrics: dict, out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    names = list(metrics.keys())
    energy = [metrics[n]["energy_reduction_pct"] for n in names]
    co2 = [metrics[n]["co2_reduction_pct"] for n in names]
    x = np.arange(len(names))
    w = 0.35
    fig, ax = plt.subplots(figsize=(6.5, 4.0), dpi=150)
    ax.bar(x - w / 2, energy, w, label="Energy reduction %", color="#1f4e79")
    ax.bar(x + w / 2, co2, w, label="CO₂ reduction %", color="#5b8c5a")
    ax.set_xticks(x)
    ax.set_xticklabels(names, rotation=15, ha="right")
    ax.set_ylabel("Reduction vs always-on baseline (%)")
    ax.set_title("Offline decision-support savings (held-out steel test)")
    ax.legend(frameon=False)
    ax.axhline(0, color="#333", lw=0.6)
    fig.tight_layout()
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def fig_model_mae(mae_table: dict, out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    names = list(mae_table.keys())
    vals = [mae_table[n] for n in names]
    fig, ax = plt.subplots(figsize=(6.5, 4.0), dpi=150)
    ax.barh(names, vals, color="#1f4e79")
    ax.set_xlabel("MAE (Usage_kWh)")
    ax.set_title("Held-out forecast MAE — UCI Steel Industry")
    fig.tight_layout()
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def fig_graphical_abstract(steel_mae: float, energy_pct: float, co2_pct: float, out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(10.4, 4.2), dpi=180)  # ~1328+ px wide at 180 dpi
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 4)
    ax.axis("off")
    ax.set_facecolor("#f3f0ea")
    fig.patch.set_facecolor("#f3f0ea")
    boxes = [
        (0.4, 1.2, 2.6, 2.0, "UCI Steel\nIndustry\nenergy + CO₂"),
        (3.5, 1.2, 2.6, 2.0, "Forecast\nHGB / baselines\n+ uncertainty"),
        (6.6, 1.2, 2.8, 2.0, "Offline\ncurtailment\npolicy (Q / rules)"),
    ]
    for x, y, w, h, text in boxes:
        rect = plt.Rectangle((x, y), w, h, fill=True, facecolor="#ffffff", edgecolor="#1f4e79", lw=1.5)
        ax.add_patch(rect)
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=11, color="#1f4e79")
    ax.annotate("", xy=(3.4, 2.2), xytext=(3.0, 2.2), arrowprops=dict(arrowstyle="->", color="#b85c38"))
    ax.annotate("", xy=(6.5, 2.2), xytext=(6.1, 2.2), arrowprops=dict(arrowstyle="->", color="#b85c38"))
    ax.text(
        5,
        0.55,
        f"Held-out MAE={steel_mae:.3f} kWh · Q-policy energy −{energy_pct:.2f}% · CO₂ −{co2_pct:.2f}%\n"
        "Software study — not plant closed-loop control",
        ha="center",
        va="center",
        fontsize=10,
        color="#333333",
    )
    ax.set_title("Khorasan SEM methods → public industrial energy decision support", fontsize=13, color="#1f4e79", pad=8)
    fig.tight_layout()
    fig.savefig(out_path, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)
