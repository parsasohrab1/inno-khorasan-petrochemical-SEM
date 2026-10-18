"""
شبیه‌ساز زنده برای داشبورد: یک نمونه محیط RL که با هر فراخوانی یک گام تصمیم
(۱۵ دقیقه شبیه‌سازی‌شده) جلو می‌رود و KPIهای لحظه‌ای را برمی‌گرداند.

داده‌ها زنده از «شبیه‌ساز» هستند، نه از SCADA واقعی.
"""

from __future__ import annotations

import threading
from collections import deque
from typing import Any

import numpy as np

from sems.config import ACTION_KEYS, DECISION_STEP_MINUTES
from sems.env import KhorasanEnergyEnv
from sems.evaluate import baseline_policy
from sems.forecasting import detect_inefficiency


class LiveSimulator:
    def __init__(self, history: int = 120):
        self._env = KhorasanEnergyEnv(seed=2024)
        self._obs, _ = self._env.reset()
        self._lock = threading.Lock()
        self._tick = 0
        self._history: deque[dict[str, Any]] = deque(maxlen=history)

    def step(self, model) -> dict[str, Any]:
        with self._lock:
            if model is not None:
                action, _ = model.predict(self._obs, deterministic=True)
            else:
                action = baseline_policy(self._obs)

            self._obs, _reward, _term, truncated, info = self._env.step(np.asarray(action))
            self._tick += 1
            state = self._env.last_observation

            point = {
                "tick": self._tick,
                "simulated_minutes": self._tick * DECISION_STEP_MINUTES,
                "profit_IRR": info["profit"],
                "energy_GJ": info["reformer_energy"],
                "emissions_ton": info["total_emissions"],
                "SEC_ammonia": info["SEC_ammonia"],
                "SEC_urea": info["SEC_urea"],
                "ammonia_flow": state["ammonia_flow"],
                "urea_flow": state["urea_flow"],
                "melamine_flow": state["melamine_flow"],
                "reformer_efficiency": state["reformer_efficiency"],
                "violations": info["violations"],
                "action": {k: float(v) for k, v in zip(ACTION_KEYS, action)},
                "alerts": detect_inefficiency(info["SEC_ammonia"], info["SEC_urea"]),
            }
            self._history.append(point)

            if truncated:
                self._obs, _ = self._env.reset()

            return {"latest": point, "history": list(self._history)}
