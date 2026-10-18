"""
Economic scenarios for the market-development tab.

Each scenario multiplies the simulator's prices (gas, electricity, ammonia, urea, melamine, carbon)
and re-runs the agent and the fixed-action baseline over the same disturbance sequence, so the
profit/emissions deltas are paired and comparable.

The multipliers are HYPOTHETICAL assumptions, not a forecast of actual current macro conditions;
edit ``SCENARIOS`` (or call ``run_custom_scenario``) to reflect your own view. Results inherit the
simulator's limitations (uncalibrated against plant data), so read them as relative sensitivities.
"""

from __future__ import annotations

import threading
import time
from typing import Any

from stable_baselines3 import PPO

from sems.evaluate import evaluate_with_model

OPERATING_FACTOR = 0.90  # share of the year the plant is assumed to run (turnarounds, outages)
EVAL_SEED = 11
CACHE_TTL_SECONDS = 600

SCENARIOS: list[dict[str, Any]] = [
    {"id": "base", "name": "پایه (قیمت‌های فعلی)", "tag": "base",
     "description": "قیمت‌ها بدون تغییر؛ مبنای مقایسه.", "multipliers": {}},
    {"id": "fert-rally", "name": "رونق قیمت جهانی کود", "tag": "price_up",
     "description": "اوره +۲۵٪، آمونیاک +۲۰٪، ملامین +۱۰٪.",
     "multipliers": {"urea": 1.25, "ammonia": 1.20, "melamine": 1.10}},
    {"id": "fert-slump", "name": "افت قیمت جهانی کود", "tag": "price_down",
     "description": "اوره −۲۰٪، آمونیاک −۱۵٪، ملامین −۱۰٪.",
     "multipliers": {"urea": 0.80, "ammonia": 0.85, "melamine": 0.90}},
    {"id": "gas-reform", "name": "اصلاح قیمت گاز خوراک", "tag": "gas_up",
     "description": "قیمت گاز +۴۰٪.", "multipliers": {"gas": 1.40}},
    {"id": "power-tariff", "name": "افزایش تعرفه برق", "tag": "power_up",
     "description": "قیمت برق +۵۰٪.", "multipliers": {"electricity": 1.50}},
    {"id": "carbon-price", "name": "قیمت‌گذاری کربن (مثلاً مکانیسم‌های مرزی کربن)", "tag": "carbon_up",
     "description": "هزینه کربن ×۴.", "multipliers": {"carbon": 4.0}},
    {"id": "fx-devaluation", "name": "کاهش ارزش ریال", "tag": "fx",
     "description": "قیمت محصولات صادراتی‌محور (اوره/آمونیاک/ملامین) +۳۰٪ ریالی، گاز و برق +۱۰٪.",
     "multipliers": {"urea": 1.30, "ammonia": 1.30, "melamine": 1.30, "gas": 1.10, "electricity": 1.10}},
    {"id": "stress", "name": "سناریوی تنش ترکیبی", "tag": "stress",
     "description": "اوره −۱۵٪، گاز +۳۰٪، کربن ×۳.",
     "multipliers": {"urea": 0.85, "gas": 1.30, "carbon": 3.0}},
]

# Strategic suggestions are attached to a scenario tag and only surfaced when the computed
# impact crosses a threshold (see _recommendations).
ACTIONS_FOR_DOWNSIDE = {
    "price_down": [
        "فروش پیشاپیش/قرارداد میان‌مدت برای بخشی از تولید اوره تا اثر افت قیمت کم شود.",
        "افزایش سهم محصولات با حاشیه بالاتر (ملامین) و بررسی بازارهای صادراتی جدید.",
    ],
    "gas_up": [
        "اولویت‌دهی به طرح‌های بازیابی حرارت و کاهش SEC (هر ۱٪ صرفه‌جویی گاز مستقیماً سود را بالا می‌برد).",
        "مذاکره برای قرارداد خوراک بلندمدت با فرمول قیمت‌گذاری مشخص.",
    ],
    "power_up": [
        "بررسی تولید برق داخلی/بازیابی انرژی و بهینه‌سازی سرعت کمپرسورها توسط عامل RL.",
    ],
    "carbon_up": [
        "کاهش شدت کربن (کاهش سوخت کمکی، بهینه‌سازی S/C) و آماده‌سازی گزارش‌دهی انتشار برای بازارهای صادراتی.",
        "ارزیابی فرصت فروش گواهی کاهش انتشار.",
    ],
    "fx": [
        "پوشش ریسک ارزی و تسویه بخشی از هزینه‌ها با درآمد ارزی؛ افزایش سهم صادرات.",
    ],
    "stress": [
        "تدوین برنامه اضطراری: کاهش بار تولید در حاشیه‌های منفی، تعویق خریدهای غیرضروری، و حفظ نقدینگی.",
    ],
}
ACTIONS_FOR_UPSIDE = {
    "price_up": [
        "افزایش پایداری تولید (کاهش توقفات برنامه‌ریزی‌نشده) و تعویق تعمیرات غیرضروری تا فصل قیمت بالا.",
        "قفل‌کردن بخشی از فروش در قیمت‌های بالا با قراردادهای میان‌مدت.",
    ],
    "fx": [
        "اولویت صادرات در دوره کاهش ارزش ریال، با رعایت الزامات ارزی.",
    ],
}

_cache: dict[str, Any] = {"ts": 0.0, "key": None, "value": None}
_cache_lock = threading.Lock()


def _run(model: PPO | None, multipliers: dict[str, float], episodes: int) -> dict[str, float]:
    result = evaluate_with_model(model, episodes=episodes, seed=EVAL_SEED, price_multipliers=multipliers)
    agent, baseline = result["agent"], result["baseline_fixed_action"]
    return {
        "agent_daily_profit_IRR": agent["total_profit_IRR"],
        "baseline_daily_profit_IRR": baseline["total_profit_IRR"],
        "agent_daily_emissions_ton": agent["total_emissions_ton"],
        "annual_profit_est_IRR": agent["total_profit_IRR"] * 365 * OPERATING_FACTOR,
    }


def _recommendations(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    recs = []
    for row in rows:
        if row["tag"] == "base":
            continue
        delta = row["delta_vs_base_pct"]
        if delta <= -10:
            actions = ACTIONS_FOR_DOWNSIDE.get(row["tag"], [])
            level = "high" if delta <= -25 else "medium"
            kind = "risk"
        elif delta >= 10:
            actions = ACTIONS_FOR_UPSIDE.get(row["tag"], [])
            level, kind = "opportunity", "opportunity"
        else:
            continue
        if actions:
            recs.append({"scenario": row["name"], "kind": kind, "level": level,
                         "impact_pct": delta, "actions": actions})
    recs.sort(key=lambda r: r["impact_pct"])
    return recs


def run_scenarios(model: PPO | None, episodes: int = 2, force: bool = False) -> dict[str, Any]:
    """Run every built-in scenario (cached for CACHE_TTL_SECONDS)."""
    key = (id(model), episodes)
    with _cache_lock:
        if not force and _cache["key"] == key and time.time() - _cache["ts"] < CACHE_TTL_SECONDS:
            return _cache["value"]

    rows = []
    for sc in SCENARIOS:
        rows.append({**sc, **_run(model, sc["multipliers"], episodes)})

    base_profit = next(r for r in rows if r["id"] == "base")["agent_daily_profit_IRR"]
    for r in rows:
        r["delta_vs_base_pct"] = (
            (r["agent_daily_profit_IRR"] - base_profit) / abs(base_profit) * 100 if base_profit else 0.0
        )
        r["agent_vs_baseline_pct"] = (
            (r["agent_daily_profit_IRR"] - r["baseline_daily_profit_IRR"]) / abs(r["baseline_daily_profit_IRR"]) * 100
            if r["baseline_daily_profit_IRR"] else 0.0
        )

    value = {
        "scenarios": rows,
        "recommendations": _recommendations(rows),
        "assumptions": {
            "operating_factor": OPERATING_FACTOR, "episodes_per_scenario": episodes,
            "note": "ضرایب سناریوها فرضی‌اند و پیش‌بینی شرایط اقتصادی واقعی نیستند؛ شبیه‌ساز با داده کارخانه کالیبره نشده است.",
        },
    }
    with _cache_lock:
        _cache.update(ts=time.time(), key=key, value=value)
    return value


def run_custom_scenario(model: PPO | None, name: str, multipliers: dict[str, float], episodes: int = 2) -> dict[str, Any]:
    base = _run(model, {}, episodes)
    res = _run(model, multipliers, episodes)
    delta = (res["agent_daily_profit_IRR"] - base["agent_daily_profit_IRR"]) / abs(base["agent_daily_profit_IRR"]) * 100
    return {"name": name, "multipliers": multipliers, **res, "delta_vs_base_pct": delta}
