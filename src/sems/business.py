"""
Business data for the dashboard tabs: raw materials / inventory / purchase list,
vendors, customers (domestic and export, current and prospective) and the stock-symbol inputs.

IMPORTANT: every seeded record is an ILLUSTRATIVE SAMPLE (``"sample": true``), not real plant,
vendor or customer data. Replace it with ERP/warehouse data via the API (or by editing the JSON
store at ``SEMS_BUSINESS_STORE``, default ``data/business_state.json``).
"""

from __future__ import annotations

import copy
import json
import math
import os
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_STORE_PATH = "data/business_state.json"

# Planning parameters for the purchase list.
SAFETY_DAYS = 10          # extra cover on top of the vendor lead time before a reorder is triggered
TARGET_COVER_DAYS = 60    # days of consumption to cover after the new delivery arrives

# Nominal daily consumption is derived from the SRS nominal production rates where possible,
# e.g. urea 55 ton/h * 24 h / 50 kg per bag.
_NOMINAL_UREA_TON_PER_DAY = 55 * 24

SEED_VENDORS: list[dict[str, Any]] = [
    {"id": "v-cat-dom", "name": "Domestic catalyst supplier (sample)", "origin": "domestic", "category": "catalyst", "rating": 3.5},
    {"id": "v-cat-for", "name": "Foreign catalyst licensor (sample)", "origin": "foreign", "category": "catalyst", "rating": 4.5},
    {"id": "v-bag-a", "name": "PP bag manufacturer A (sample)", "origin": "domestic", "category": "packaging", "rating": 4.0},
    {"id": "v-bag-b", "name": "PP bag manufacturer B (sample)", "origin": "domestic", "category": "packaging", "rating": 3.8},
    {"id": "v-chem", "name": "Industrial chemicals distributor (sample)", "origin": "domestic", "category": "chemicals", "rating": 4.0},
    {"id": "v-lube", "name": "Lubricants distributor (sample)", "origin": "domestic", "category": "lubricants", "rating": 4.2},
]

# supply == "pipeline" items are not stocked / not purchasable from vendors.
SEED_MATERIALS: list[dict[str, Any]] = [
    {
        "id": "nat-gas", "name_fa": "گاز طبیعی (خوراک و سوخت)", "category": "feedstock", "unit": "Nm3",
        "supply": "pipeline", "stock": None, "daily_use": 100_000 * 24, "offers": [],
    },
    {
        "id": "ref-cat", "name_fa": "کاتالیست ریفرمینگ (نیکل)", "category": "catalyst", "unit": "kg",
        "supply": "purchase", "stock": 42_000, "daily_use": 40,
        "offers": [
            {"vendor_id": "v-cat-dom", "unit_price_irr": 2_400_000, "lead_time_days": 150, "moq": 1000},
            {"vendor_id": "v-cat-for", "unit_price_irr": 3_900_000, "lead_time_days": 240, "moq": 1000},
        ],
    },
    {
        "id": "shift-cat", "name_fa": "کاتالیست شیفت (HTS/LTS)", "category": "catalyst", "unit": "kg",
        "supply": "purchase", "stock": 12_000, "daily_use": 18,
        "offers": [
            {"vendor_id": "v-cat-dom", "unit_price_irr": 1_800_000, "lead_time_days": 120, "moq": 500},
            {"vendor_id": "v-cat-for", "unit_price_irr": 2_900_000, "lead_time_days": 200, "moq": 500},
        ],
    },
    {
        "id": "syn-cat", "name_fa": "کاتالیست سنتز آمونیاک (آهن)", "category": "catalyst", "unit": "kg",
        "supply": "purchase", "stock": 2_100, "daily_use": 22,
        "offers": [
            {"vendor_id": "v-cat-for", "unit_price_irr": 4_200_000, "lead_time_days": 210, "moq": 500},
            {"vendor_id": "v-cat-dom", "unit_price_irr": 2_700_000, "lead_time_days": 170, "moq": 500},
        ],
    },
    {
        "id": "zno", "name_fa": "جاذب سولفور (ZnO)", "category": "catalyst", "unit": "kg",
        "supply": "purchase", "stock": 9_000, "daily_use": 25,
        "offers": [{"vendor_id": "v-cat-dom", "unit_price_irr": 900_000, "lead_time_days": 90, "moq": 500}],
    },
    {
        "id": "pp-bag", "name_fa": "کیسه پلی‌پروپیلن ۵۰ کیلوگرمی (اوره)", "category": "packaging", "unit": "bag",
        "supply": "purchase", "stock": 400_000, "daily_use": int(_NOMINAL_UREA_TON_PER_DAY * 1000 / 50),
        "offers": [
            {"vendor_id": "v-bag-a", "unit_price_irr": 62_000, "lead_time_days": 20, "moq": 50_000},
            {"vendor_id": "v-bag-b", "unit_price_irr": 58_000, "lead_time_days": 35, "moq": 100_000},
        ],
    },
    {
        "id": "anticake", "name_fa": "افزودنی ضد کلوخه‌شدن اوره", "category": "chemicals", "unit": "kg",
        "supply": "purchase", "stock": 30_000, "daily_use": 650,
        "offers": [{"vendor_id": "v-chem", "unit_price_irr": 210_000, "lead_time_days": 25, "moq": 5_000}],
    },
    {
        "id": "cw-chem", "name_fa": "مواد شیمیایی آب خنک‌کن (ضدرسوب/بیوساید)", "category": "chemicals", "unit": "L",
        "supply": "purchase", "stock": 3_100, "daily_use": 120,
        "offers": [{"vendor_id": "v-chem", "unit_price_irr": 150_000, "lead_time_days": 18, "moq": 1_000}],
    },
    {
        "id": "lube", "name_fa": "روغن روانکار کمپرسورها", "category": "lubricants", "unit": "L",
        "supply": "purchase", "stock": 12_000, "daily_use": 90,
        "offers": [{"vendor_id": "v-lube", "unit_price_irr": 320_000, "lead_time_days": 30, "moq": 2_000}],
    },
]

SEED_CUSTOMERS: list[dict[str, Any]] = [
    {"id": "c-dom-1", "name": "Domestic fertilizer distributors (sample)", "market": "domestic", "status": "current",
     "products": ["urea"], "annual_volume_ton": 200_000, "region": "Iran", "stage": "active",
     "next_step": "Renew annual supply agreement"},
    {"id": "c-dom-2", "name": "Domestic resin / adhesive industry (sample)", "market": "domestic", "status": "current",
     "products": ["melamine"], "annual_volume_ton": 6_000, "region": "Iran", "stage": "active",
     "next_step": "Quality review meeting"},
    {"id": "c-dom-3", "name": "Domestic industrial ammonia users (sample)", "market": "domestic", "status": "current",
     "products": ["ammonia", "liquid nitrogen"], "annual_volume_ton": 40_000, "region": "Iran", "stage": "active",
     "next_step": "Delivery schedule update"},
    {"id": "c-exp-1", "name": "Export buyer group - neighbouring markets (sample)", "market": "export", "status": "current",
     "products": ["urea"], "annual_volume_ton": 120_000, "region": "Neighbouring countries", "stage": "active",
     "next_step": "Review payment terms and logistics"},
    {"id": "c-dom-4", "name": "Domestic MDF / laminate industry (prospect)", "market": "domestic", "status": "prospect",
     "products": ["melamine"], "annual_volume_ton": 4_000, "region": "Iran", "stage": "negotiation",
     "next_step": "Send product specification and price offer"},
    {"id": "c-exp-2", "name": "Central Asia agricultural importers (prospect)", "market": "export", "status": "prospect",
     "products": ["urea"], "annual_volume_ton": 80_000, "region": "Central Asia", "stage": "lead",
     "next_step": "Rail / road logistics feasibility study"},
    {"id": "c-exp-3", "name": "South Asia / Far East fertilizer traders (prospect)", "market": "export", "status": "prospect",
     "products": ["urea", "ammonia"], "annual_volume_ton": 100_000, "region": "Asia", "stage": "lead",
     "next_step": "Market entry study and payment channel assessment"},
    {"id": "c-exp-4", "name": "Brazil / Latin America distributors (prospect)", "market": "export", "status": "prospect",
     "products": ["urea"], "annual_volume_ton": 60_000, "region": "Latin America", "stage": "lead",
     "next_step": "Assess freight cost vs. delivered price competitiveness"},
]

STOCK_INFO = {
    "company_fa": "پتروشیمی خراسان",
    "symbol_fa": "خراسان",
    "symbol_latin": "KRSN1",
    "market": "بورس تهران - بازار دوم",
    "history": "پذیرش اولیه در فرابورس (۲۰۱۳)، انتقال به بازار دوم بورس تهران (۲۰۱۹)",
    "parent": "شرکت سرمایه‌گذاری نفت، گاز و پتروشیمی تأمین (تاپیکو)",
    "sources": [
        {"title": "Wikipedia - Khorasan Petrochemical Company", "url": "https://en.wikipedia.org/wiki/Khorasan_Petrochemical_Company"},
        {"title": "Nabze Bourse fundamental analysis", "url": "https://nabzebourse.com/fa/news/39605/تحلیل-بنیادی-یک-پتروشیمی-سود-هر-سهم-خراسان-در-9-ماهه-چقدر-شد"},
    ],
    "official_links": [
        {"title": "TSETMC (live price, share count)", "url": "https://www.tsetmc.com"},
        {"title": "Codal (financial statements, notices)", "url": "https://www.codal.ir"},
    ],
    "note": "تعداد سهام، قیمت و ISIN در این سیستم ثابت نشده‌اند؛ از TSETMC/کدال وارد کنید.",
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class BusinessStore:
    """Small JSON-file-backed store; thread-safe, seeded with illustrative samples."""

    def __init__(self, path: str | None = None):
        self._path = Path(path or os.environ.get("SEMS_BUSINESS_STORE", DEFAULT_STORE_PATH))
        self._lock = threading.RLock()
        self._state = self._load()

    # ---- persistence -------------------------------------------------------------------
    def _seed(self) -> dict[str, Any]:
        def flag(rows: list[dict]) -> list[dict]:
            return [{**copy.deepcopy(r), "sample": True} for r in rows]

        return {
            "vendors": flag(SEED_VENDORS),
            "materials": flag(SEED_MATERIALS),
            "customers": flag(SEED_CUSTOMERS),
            "stocktakes": [],
            "stock_inputs": {"price_irr": None, "shares": None, "updated_at": None},
        }

    def _load(self) -> dict[str, Any]:
        if self._path.exists():
            try:
                return json.loads(self._path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                pass
        return self._seed()

    def _save(self) -> None:
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            self._path.write_text(json.dumps(self._state, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError:
            pass  # persistence is best effort; in-memory state stays authoritative

    # ---- inventory ---------------------------------------------------------------------
    def _vendor_map(self) -> dict[str, dict]:
        return {v["id"]: v for v in self._state["vendors"]}

    def materials(self) -> list[dict[str, Any]]:
        with self._lock:
            out = []
            for m in self._state["materials"]:
                row = copy.deepcopy(m)
                if m["supply"] == "pipeline" or m["stock"] is None:
                    row.update(days_cover=None, status="pipeline")
                else:
                    cover = m["stock"] / m["daily_use"] if m["daily_use"] else math.inf
                    min_lead = min((o["lead_time_days"] for o in m["offers"]), default=0)
                    if cover < min_lead:
                        status = "critical"
                    elif cover < min_lead + SAFETY_DAYS:
                        status = "reorder"
                    else:
                        status = "ok"
                    row.update(days_cover=round(cover, 1), status=status)
                out.append(row)
            return out

    def record_stocktake(self, material_id: str, counted_qty: float, note: str = "") -> dict[str, Any]:
        with self._lock:
            material = next((m for m in self._state["materials"] if m["id"] == material_id), None)
            if material is None:
                raise KeyError(material_id)
            if material["supply"] == "pipeline":
                raise ValueError("Pipeline-supplied items are not stocked")
            book = material["stock"]
            variance = counted_qty - book
            entry = {
                "ts": _now(), "material_id": material_id, "name_fa": material["name_fa"], "unit": material["unit"],
                "book_qty": book, "counted_qty": counted_qty, "variance": variance,
                "variance_pct": round(variance / book * 100, 2) if book else None, "note": note,
            }
            material["stock"] = counted_qty
            self._state["stocktakes"].append(entry)
            self._state["stocktakes"] = self._state["stocktakes"][-200:]
            self._save()
            return entry

    def stocktakes(self) -> list[dict[str, Any]]:
        with self._lock:
            return list(reversed(self._state["stocktakes"]))

    def vendors(self) -> list[dict[str, Any]]:
        with self._lock:
            return copy.deepcopy(self._state["vendors"])

    def purchase_list(self) -> dict[str, Any]:
        """Items that need ordering, with the recommended vendor, quantity and cost."""
        with self._lock:
            vendors = self._vendor_map()
            lines = []
            for m in self._state["materials"]:
                if m["supply"] == "pipeline" or not m["offers"]:
                    continue
                daily = m["daily_use"]
                cover = m["stock"] / daily if daily else math.inf
                offers = []
                for o in m["offers"]:
                    needed = daily * (o["lead_time_days"] + TARGET_COVER_DAYS) - m["stock"]
                    qty = max(o["moq"], math.ceil(needed / o["moq"]) * o["moq"]) if needed > 0 else 0
                    offers.append({
                        **o, "vendor_name": vendors.get(o["vendor_id"], {}).get("name", o["vendor_id"]),
                        "origin": vendors.get(o["vendor_id"], {}).get("origin"),
                        "order_qty": qty, "total_cost_irr": qty * o["unit_price_irr"],
                        "arrives_before_stockout": o["lead_time_days"] <= cover,
                    })
                min_lead = min(o["lead_time_days"] for o in offers)
                if cover >= min_lead + SAFETY_DAYS:
                    continue  # healthy stock, nothing to order
                # Prefer offers that arrive before stock-out, then the cheapest; otherwise the fastest.
                safe = [o for o in offers if o["arrives_before_stockout"] and o["order_qty"] > 0]
                chosen = min(safe, key=lambda o: o["total_cost_irr"]) if safe else min(offers, key=lambda o: o["lead_time_days"])
                lines.append({
                    "material_id": m["id"], "name_fa": m["name_fa"], "unit": m["unit"], "stock": m["stock"],
                    "daily_use": daily, "days_cover": round(cover, 1),
                    "urgency": "critical" if cover < min_lead else "reorder",
                    "recommended": chosen, "alternatives": [o for o in offers if o is not chosen],
                })
            lines.sort(key=lambda r: (r["urgency"] != "critical", r["days_cover"]))
            return {
                "lines": lines,
                "total_cost_irr": sum(l["recommended"]["total_cost_irr"] for l in lines),
                "params": {"safety_days": SAFETY_DAYS, "target_cover_days": TARGET_COVER_DAYS},
            }

    # ---- customers ---------------------------------------------------------------------
    def customers(self) -> list[dict[str, Any]]:
        with self._lock:
            return copy.deepcopy(self._state["customers"])

    def add_customer(self, data: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            entry = {**data, "id": f"c-{len(self._state['customers']) + 1}-{int(datetime.now().timestamp())}", "sample": False}
            self._state["customers"].append(entry)
            self._save()
            return entry

    # ---- stock symbol ------------------------------------------------------------------
    def stock_inputs(self) -> dict[str, Any]:
        with self._lock:
            return dict(self._state["stock_inputs"])

    def set_stock_inputs(self, price_irr: float | None, shares: float | None) -> dict[str, Any]:
        with self._lock:
            self._state["stock_inputs"] = {"price_irr": price_irr, "shares": shares, "updated_at": _now()}
            self._save()
            return dict(self._state["stock_inputs"])
