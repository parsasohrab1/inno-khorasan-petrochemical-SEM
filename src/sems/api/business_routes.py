"""Routes for the business tabs: inventory/purchasing, customers, market scenarios and stock symbol."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from sems import scenarios
from sems.api import deps, security
from sems.business import STOCK_INFO, BusinessStore

router = APIRouter(dependencies=[Depends(security.get_current_user)])
store = BusinessStore()


class StocktakeIn(BaseModel):
    material_id: str
    counted_qty: float = Field(ge=0)
    note: str = ""


class CustomerIn(BaseModel):
    name: str = Field(min_length=1)
    market: Literal["domestic", "export"]
    status: Literal["current", "prospect"]
    products: list[str] = Field(default_factory=list)
    annual_volume_ton: float = Field(default=0, ge=0)
    region: str = ""
    stage: str = "lead"
    next_step: str = ""


class CustomScenarioIn(BaseModel):
    name: str = "Custom scenario"
    multipliers: dict[Literal["gas", "electricity", "ammonia", "urea", "melamine", "carbon"], float]


class StockInputsIn(BaseModel):
    price_irr: float | None = Field(default=None, gt=0)
    shares: float | None = Field(default=None, gt=0)


@router.get("/materials")
def get_materials() -> dict:
    return {"materials": store.materials(), "stocktakes": store.stocktakes()[:15]}


@router.post("/inventory/count")
def post_stocktake(body: StocktakeIn) -> dict:
    try:
        return store.record_stocktake(body.material_id, body.counted_qty, body.note)
    except KeyError:
        raise HTTPException(status_code=404, detail="Unknown material_id")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/purchase-list")
def get_purchase_list() -> dict:
    return store.purchase_list()


@router.get("/vendors")
def get_vendors() -> dict:
    return {"vendors": store.vendors()}


@router.get("/customers")
def get_customers() -> dict:
    return {"customers": store.customers()}


@router.post("/customers")
def post_customer(body: CustomerIn) -> dict:
    return store.add_customer(body.model_dump())


@router.get("/market/scenarios")
def get_scenarios(episodes: int = 2, refresh: bool = False) -> dict:
    episodes = max(1, min(episodes, 5))
    return scenarios.run_scenarios(deps.get_model(), episodes=episodes, force=refresh)


@router.post("/market/scenarios/custom")
def post_custom_scenario(body: CustomScenarioIn) -> dict:
    return scenarios.run_custom_scenario(deps.get_model(), body.name, dict(body.multipliers))


@router.get("/stock/info")
def get_stock_info() -> dict:
    inputs = store.stock_inputs()
    price, shares = inputs["price_irr"], inputs["shares"]
    market_cap = price * shares if price and shares else None

    # Relative earnings sensitivity per scenario from the simulator (NOT a valuation).
    sensitivity = [
        {"name": s["name"], "earnings_impact_pct": s["delta_vs_base_pct"]}
        for s in scenarios.run_scenarios(deps.get_model())["scenarios"]
        if s["id"] != "base"
    ]
    return {**STOCK_INFO, "inputs": inputs, "market_cap_irr": market_cap, "sensitivity": sensitivity,
            "sensitivity_note": "اثر نسبی سناریوها بر سود شبیه‌سازی‌شده؛ ارزش‌گذاری یا توصیه سرمایه‌گذاری نیست."}


@router.post("/stock/inputs")
def post_stock_inputs(body: StockInputsIn) -> dict:
    return store.set_stock_inputs(body.price_irr, body.shares)
