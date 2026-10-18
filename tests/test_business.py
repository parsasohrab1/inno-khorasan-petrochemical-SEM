import pytest
from fastapi.testclient import TestClient

from sems import scenarios
from sems.api.main import app
from sems.api.security import DEMO_USERNAME
from sems.business import BusinessStore


@pytest.fixture
def store(tmp_path):
    return BusinessStore(str(tmp_path / "state.json"))


def test_seed_data_is_flagged_as_sample(store):
    assert all(m["sample"] for m in store.materials())
    assert all(c["sample"] for c in store.customers())


def test_pipeline_material_has_no_stock_status(store):
    gas = next(m for m in store.materials() if m["id"] == "nat-gas")
    assert gas["status"] == "pipeline" and gas["days_cover"] is None


def test_purchase_list_flags_low_stock_and_skips_healthy(store):
    lines = {l["material_id"]: l for l in store.purchase_list()["lines"]}
    assert "pp-bag" in lines                    # 400k bags vs ~26k/day -> short cover
    assert "ref-cat" not in lines               # large stock, nothing to order
    rec = lines["pp-bag"]["recommended"]
    assert rec["order_qty"] > 0 and rec["order_qty"] % rec["moq"] == 0
    assert rec["total_cost_irr"] == rec["order_qty"] * rec["unit_price_irr"]


def test_stocktake_updates_stock_and_records_variance(store):
    entry = store.record_stocktake("lube", 11_000, "annual count")
    assert entry["variance"] == -1_000
    assert next(m for m in store.materials() if m["id"] == "lube")["stock"] == 11_000
    assert store.stocktakes()[0]["material_id"] == "lube"


def test_stocktake_rejects_unknown_and_pipeline_items(store):
    with pytest.raises(KeyError):
        store.record_stocktake("nope", 1)
    with pytest.raises(ValueError):
        store.record_stocktake("nat-gas", 1)


def test_state_persists_to_disk(tmp_path):
    path = str(tmp_path / "state.json")
    BusinessStore(path).record_stocktake("lube", 5_000)
    assert next(m for m in BusinessStore(path).materials() if m["id"] == "lube")["stock"] == 5_000


def test_scenarios_are_paired_and_ordered_sensibly():
    result = scenarios.run_scenarios(None, episodes=1, force=True)
    by_id = {s["id"]: s for s in result["scenarios"]}
    assert by_id["base"]["delta_vs_base_pct"] == pytest.approx(0)
    assert by_id["fert-rally"]["delta_vs_base_pct"] > 0       # higher product prices raise profit
    assert by_id["fert-slump"]["delta_vs_base_pct"] < 0       # lower product prices cut profit


client = TestClient(app)


def _headers():
    r = client.post("/auth/token", data={"username": DEMO_USERNAME, "password": "changeme"})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.mark.parametrize("path", ["/materials", "/purchase-list", "/customers", "/vendors", "/market/scenarios", "/stock/info"])
def test_business_routes_require_auth(path):
    assert client.get(path).status_code == 401


def test_business_routes_work_with_auth():
    h = _headers()
    assert client.get("/materials", headers=h).json()["materials"]
    assert "lines" in client.get("/purchase-list", headers=h).json()
    created = client.post("/customers", headers=h, json={"name": "Test buyer", "market": "export", "status": "prospect"})
    assert created.status_code == 200 and created.json()["sample"] is False
    assert any(c["name"] == "Test buyer" for c in client.get("/customers", headers=h).json()["customers"])
    assert client.post("/inventory/count", headers=h, json={"material_id": "nope", "counted_qty": 1}).status_code == 404
    info = client.get("/stock/info", headers=h).json()
    assert info["symbol_latin"] == "KRSN1" and info["market_cap_irr"] is None
    out = client.post("/stock/inputs", headers=h, json={"price_irr": 100, "shares": 1000}).json()
    assert out["price_irr"] == 100
    assert client.get("/stock/info", headers=h).json()["market_cap_irr"] == 100_000
