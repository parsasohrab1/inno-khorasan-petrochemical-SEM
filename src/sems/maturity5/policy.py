"""Offline energy–carbon decision support policies (not closed-loop plant control)."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass
class PolicyEpisode:
    name: str
    energy_kwh: float
    co2_t: float
    curtail_steps: float
    mean_reward: float
    n_steps: int


def step_cost(usage: float, co2: float, *, energy_price: float = 1.0, carbon_price: float = 50.0) -> float:
    """Scalar cost used as negative reward (relative units, not IRR)."""
    return energy_price * usage + carbon_price * co2


def always_baseline(usage: np.ndarray, co2: np.ndarray) -> PolicyEpisode:
    costs = np.array([step_cost(u, c) for u, c in zip(usage, co2)])
    return PolicyEpisode(
        name="always_on_baseline",
        energy_kwh=float(usage.sum()),
        co2_t=float(co2.sum()),
        curtail_steps=0.0,
        mean_reward=float((-costs).mean()),
        n_steps=int(len(usage)),
    )


def rule_based_curtail(
    usage: np.ndarray,
    co2: np.ndarray,
    load_ord: np.ndarray,
    pred_usage: np.ndarray,
    *,
    usage_threshold: float,
    curtail_frac: float = 0.12,
) -> PolicyEpisode:
    """
    Curtail only on Light_Load steps when predicted usage exceeds a threshold.
    Medium/Maximum load periods are never curtailed (proxy production constraint).
    Applied reduction is simulated offline — not a plant setpoint command.
    """
    curtail = (load_ord == 0) & (pred_usage >= usage_threshold)
    adj_usage = usage.copy()
    adj_co2 = co2.copy()
    adj_usage[curtail] *= 1.0 - curtail_frac
    # Scale CO2 with usage under constant intensity assumption for curtailed steps.
    intensity = np.divide(co2, np.maximum(usage, 1e-6))
    adj_co2[curtail] = adj_usage[curtail] * intensity[curtail]
    costs = np.array([step_cost(u, c) for u, c in zip(adj_usage, adj_co2)])
    return PolicyEpisode(
        name="rule_lightload_curtail",
        energy_kwh=float(adj_usage.sum()),
        co2_t=float(adj_co2.sum()),
        curtail_steps=float(curtail.mean()),
        mean_reward=float((-costs).mean()),
        n_steps=int(len(usage)),
    )


def train_tabular_q(
    usage: np.ndarray,
    co2: np.ndarray,
    load_ord: np.ndarray,
    pred_usage: np.ndarray,
    *,
    n_usage_bins: int = 8,
    episodes: int = 8,
    alpha: float = 0.2,
    gamma: float = 0.9,
    eps: float = 0.15,
    curtail_frac: float = 0.12,
    seed: int = 42,
) -> np.ndarray:
    """
    Tiny tabular Q-learning over (usage_bin, load_ord) → {0=keep, 1=curtail}.
    Training uses historical replay with simulated curtail rewards. Offline only.
    """
    rng = np.random.default_rng(seed)
    edges = np.quantile(pred_usage, np.linspace(0, 1, n_usage_bins + 1))
    edges[0] -= 1e-9
    edges[-1] += 1e-9
    bins = np.clip(np.digitize(pred_usage, edges) - 1, 0, n_usage_bins - 1)
    q = np.zeros((n_usage_bins, 3, 2), dtype=float)

    for _ in range(episodes):
        order = rng.permutation(len(usage))
        for t in order:
            s0, s1 = bins[t], int(load_ord[t])
            # Action 1 illegal on non-light load → large penalty if chosen.
            for a in (0, 1):
                if a == 1 and s1 != 0:
                    reward = -1e3
                    u, c = usage[t], co2[t]
                elif a == 1:
                    u = usage[t] * (1.0 - curtail_frac)
                    c = co2[t] * (1.0 - curtail_frac)
                    reward = -step_cost(u, c)
                else:
                    reward = -step_cost(usage[t], co2[t])
                # Self-loop next-state approximation for batch offline update.
                best_next = q[s0, s1].max()
                q[s0, s1, a] = (1 - alpha) * q[s0, s1, a] + alpha * (reward + gamma * best_next)
            # epsilon-greedy nudge unused — batch updates cover both actions.
            _ = eps
    return q


def apply_q_policy(
    usage: np.ndarray,
    co2: np.ndarray,
    load_ord: np.ndarray,
    pred_usage: np.ndarray,
    q: np.ndarray,
    *,
    curtail_frac: float = 0.12,
) -> PolicyEpisode:
    n_usage_bins = q.shape[0]
    edges = np.quantile(pred_usage, np.linspace(0, 1, n_usage_bins + 1))
    edges[0] -= 1e-9
    edges[-1] += 1e-9
    bins = np.clip(np.digitize(pred_usage, edges) - 1, 0, n_usage_bins - 1)

    adj_usage = usage.copy()
    adj_co2 = co2.copy()
    curtail = np.zeros(len(usage), dtype=bool)
    for t in range(len(usage)):
        s0, s1 = bins[t], int(load_ord[t])
        a = int(np.argmax(q[s0, s1]))
        if a == 1 and s1 == 0:
            curtail[t] = True
            adj_usage[t] *= 1.0 - curtail_frac
            adj_co2[t] *= 1.0 - curtail_frac
    costs = np.array([step_cost(u, c) for u, c in zip(adj_usage, adj_co2)])
    return PolicyEpisode(
        name="tabular_q_curtail",
        energy_kwh=float(adj_usage.sum()),
        co2_t=float(adj_co2.sum()),
        curtail_steps=float(curtail.mean()),
        mean_reward=float((-costs).mean()),
        n_steps=int(len(usage)),
    )


def relative_savings(baseline: PolicyEpisode, policy: PolicyEpisode) -> dict:
    return {
        "energy_reduction_pct": 100.0 * (baseline.energy_kwh - policy.energy_kwh) / baseline.energy_kwh,
        "co2_reduction_pct": 100.0 * (baseline.co2_t - policy.co2_t) / baseline.co2_t,
        "reward_uplift_pct": 100.0
        * (policy.mean_reward - baseline.mean_reward)
        / abs(baseline.mean_reward),
        "curtail_step_fraction": policy.curtail_steps,
    }
