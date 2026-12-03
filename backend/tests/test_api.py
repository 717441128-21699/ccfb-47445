import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import catalog, db, domain
from app.main import create_app


@pytest.fixture()
def client(monkeypatch, tmp_path):
    db.DB_PATH = tmp_path / "test.db"
    db.init_db(db.DB_PATH)
    with TestClient(create_app()) as c:
        yield c


def wedding_payload(**kw):
    base = dict(
        host_name="张德贵",
        kind="wedding",
        event_date="2026-12-18",
        address="李渡镇双河村三组",
        tables=30,
        dish_ids=next(p["dish_ids"] for p in catalog.PRESETS if p["id"] == "wedding18"),
    )
    base.update(kw)
    return base


def test_catalog_endpoint(client):
    r = client.get("/api/catalog")
    assert r.status_code == 200
    body = r.json()
    assert len(body["dishes"]) >= 30
    assert len(body["markets"]) == 4
    assert any(p["id"] == "funeral15" for p in body["presets"])


def test_menu_check_reports_collision_and_order(client):
    r = client.post("/api/menus/check", json={"kind": "funeral", "dish_ids": ["d01", "h01", "c01"]})
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is False
    assert any("喜庆" in e for e in body["errors"])


def test_create_banquet_builds_prep_and_purchase(client):
    r = client.post("/api/banquets", json=wedding_payload())
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["tables"] == 30
    assert b["menu"]["serve_order"][-1] == "d02"
    assert b["prep"]["reserve_tables"] == 3
    assert b["prep"]["purchase"]["markets"], "采购单要分到市场"
    assert b["serving_stats"]["total_doses"] == 30 * 18
    # 采购按市场分组，每项都有包装单位和单价
    for m in b["prep"]["purchase"]["markets"]:
        assert m["items"]
        for it in m["items"]:
            assert it["purchase_qty"] > 0
            assert it["cost_cents"] >= 0


def test_create_rejects_odd_wedding_and_same_day_stove_overload(client):
    odd = list(wedding_payload()["dish_ids"])[:-1]
    r = client.post("/api/banquets", json=wedding_payload(dish_ids=odd))
    assert r.status_code == 400
    assert any("单数" in e for e in r.json()["errors"])

    # 5 口灶的一场，同日再排一场 5 口的就超了 6 口
    client.post("/api/banquets", json=wedding_payload())
    second = next(d for p in catalog.PRESETS if p["id"] == "wedding12" for d in [p["dish_ids"]])
    r = client.post("/api/banquets", json=wedding_payload(
        host_name="王二", dish_ids=next(p["dish_ids"] for p in catalog.PRESETS if p["id"] == "wedding18")))
    # 同样 5 口灶，30 桌已经占 5，剩 1 口不够
    assert r.status_code == 400
    assert any("灶口" in e for e in r.json()["errors"])


def test_small_banquet_fits_same_day(client):
    small12 = next(p["dish_ids"] for p in catalog.PRESETS if p["id"] == "wedding12")
    client.post("/api/banquets", json=wedding_payload(dish_ids=small12))
    small = dict(wedding_payload(host_name="李四", tables=10, kind="funeral"),
                 dish_ids=next(p["dish_ids"] for p in catalog.PRESETS if p["id"] == "funeral9"))
    r = client.post("/api/banquets", json=small)
    assert r.status_code == 200, r.text
    schedule = client.get("/api/schedule/2026-12-18").json()
    assert schedule["used"] <= schedule["inventory"]
    assert len(schedule["banquets"]) == 2


def test_restricted_table_swap_changes_only_that_table(client):
    b = client.post("/api/banquets", json=wedding_payload(tables=5)).json()
    r = client.patch(f"/api/banquets/{b['id']}/prep", json={
        "tables": 5,
        "tables_detail": [{"table_no": 4, "restrictions": ["spicy", "peanut"]}],
        "head_chef_note": "第4桌是女方亲戚，忌辣忌花生",
    })
    assert r.status_code == 200, r.text
    d = r.json()
    t4 = next(t for t in d["tables_state"] if t["table_no"] == 4)
    t1 = next(t for t in d["tables_state"] if t["table_no"] == 1)
    assert t4["restrictions"] == ["spicy", "peanut"]
    assert t4["menu"] != t1["menu"] or t4["replacements"]
    assert t4["replacements"], "忌口桌要有换菜记录"
    assert len(t4["menu"]) == len(t1["menu"])


def test_host_can_mark_restricted_tables_at_order_time(client):
    payload = wedding_payload(tables=4)
    payload["tables_detail"] = [{"table_no": 2, "restrictions": ["spicy"]}]
    r = client.post("/api/banquets", json=payload)
    assert r.status_code == 200, r.text
    b = r.json()
    t2 = next(t for t in b["tables_state"] if t["table_no"] == 2)
    t1 = next(t for t in b["tables_state"] if t["table_no"] == 1)
    assert t2["restrictions"] == ["spicy"]
    assert t2["replacements"] and t2["menu"] != t1["menu"]
    assert len(t2["menu"]) == len(t1["menu"]) == 18
    # 忌口桌的换菜已经体现在采购里：辣菜少备一桌、替换菜多备一桌
    usage = b["prep"]["dish_usage"]
    base = next(p["dish_ids"] for p in catalog.PRESETS if p["id"] == "wedding18")
    spicy = [catalog.DISH_BY_ID[d].name for d in base if "spicy" in catalog.DISH_BY_ID[d].tags]
    assert usage[spicy[0]]["tables"] == 3


def test_serving_progress_and_advance_order(client):
    b = client.post("/api/banquets", json=wedding_payload(tables=3)).json()
    bid, order = b["id"], b["menu"]["serve_order"]
    t1 = b["tables_state"][0]
    assert t1["progress"] == 0 and t1["next_dish"] == order[0]

    r = client.post(f"/api/banquets/{bid}/advance", json={"table_no": 1, "served_by": "王小妹"})
    d = r.json()
    t1 = next(t for t in d["tables_state"] if t["table_no"] == 1)
    assert t1["progress"] == 1 and t1["next_dish"] == order[1]

    # 只有 1 号桌动了，别的桌还是 0
    t2 = next(t for t in d["tables_state"] if t["table_no"] == 2)
    assert t2["progress"] == 0
    assert d["serving_stats"]["served_doses"] == 1


def test_serving_rejects_unknown_dish_and_bad_table(client):
    b = client.post("/api/banquets", json=wedding_payload(tables=3)).json()
    bid = b["id"]
    r = client.post(f"/api/banquets/{bid}/serve", json={"table_no": 1, "dish_id": "zzz"})
    assert r.status_code == 400
    r = client.post(f"/api/banquets/{bid}/serve", json={"table_no": 99, "dish_id": b["menu"]["serve_order"][0]})
    assert r.status_code == 400


def test_unmark_serving(client):
    b = client.post("/api/banquets", json=wedding_payload(tables=2)).json()
    bid, first = b["id"], b["menu"]["serve_order"][0]
    client.post(f"/api/banquets/{bid}/serve", json={"table_no": 1, "dish_id": first})
    d = client.delete(f"/api/banquets/{bid}/serve/1/{first}").json()
    t1 = next(t for t in d["tables_state"] if t["table_no"] == 1)
    assert t1["progress"] == 0


def test_extra_tables_use_reserve_then_restock(client):
    b = client.post("/api/banquets", json=wedding_payload(tables=10)).json()
    bid = b["id"]
    r = client.post(f"/api/banquets/{bid}/extra-tables", json={"tables": 2}).json()
    assert r["total_tables"] == 12
    rec = r["extra_orders"][-1]["purchase"]
    assert rec["fully_covered_by_stock"] is True, rec
    assert rec["purchase"]["items"] == []

    r = client.post(f"/api/banquets/{bid}/extra-tables", json={"tables": 4}).json()
    rec = r["extra_orders"][-1]["purchase"]
    assert r["total_tables"] == 16
    assert rec["purchase"]["items"], "余量用完后要进补采购单"
    assert rec["used_from_stock"]
    # 补采购单按市场分组
    assert all(m["items"] for m in rec["purchase"]["markets"])


def test_repeated_extra_tables_do_not_reuse_the_same_reserve(client):
    b = client.post("/api/banquets", json=wedding_payload(tables=10)).json()
    bid = b["id"]
    first = client.post(f"/api/banquets/{bid}/extra-tables", json={"tables": 3}).json()
    assert first["extra_orders"][-1]["purchase"]["fully_covered_by_stock"] is True
    second = client.post(f"/api/banquets/{bid}/extra-tables", json={"tables": 3}).json()
    rec = second["extra_orders"][-1]["purchase"]
    # 余量只有 3 桌，第一次加桌就吃完了；第二次加 3 桌必须进补采购
    assert rec["fully_covered_by_stock"] is False, rec
    assert rec["purchase"]["items"], rec


def test_serving_progress_survives_table_count_change(client):
    b = client.post("/api/banquets", json=wedding_payload(tables=4)).json()
    bid, order = b["id"], b["menu"]["serve_order"]
    client.post(f"/api/banquets/{bid}/serve", json={"table_no": 2, "dish_id": order[0]})
    d = client.patch(f"/api/banquets/{bid}/prep", json={"tables": 6, "tables_detail": []}).json()
    t2 = next(t for t in d["tables_state"] if t["table_no"] == 2)
    assert t2["progress"] == 1, t2
    assert d["serving_stats"]["served_doses"] == 1


def test_new_extra_tables_appear_in_serving_board(client):
    b = client.post("/api/banquets", json=wedding_payload(tables=4)).json()
    bid = b["id"]
    d = client.post(f"/api/banquets/{bid}/extra-tables", json={"tables": 2}).json()
    assert len(d["tables_state"]) == 6
    assert d["tables_state"][-1]["is_extra"] is True
    assert d["tables_state"][-1]["total_dishes"] == 18


def test_websocket_pushes_serving_to_other_clients(client):
    b = client.post("/api/banquets", json=wedding_payload(tables=3)).json()
    bid = b["id"]
    with client.websocket_connect(f"/ws/banquets/{bid}") as ws:
        first = ws.receive_json()
        assert first["type"] == "snapshot"
        assert first["data"]["id"] == bid
        client.post(f"/api/banquets/{bid}/advance", json={"table_no": 2, "served_by": "帮工甲"})
        ev = ws.receive_json()
        assert ev["type"] == "serving.marked"
        assert ev["data"]["table_no"] == 2
        assert ev["data"]["dish_name"]
        client.post(f"/api/banquets/{bid}/extra-tables", json={"tables": 2})
        ev = ws.receive_json()
        assert ev["type"] == "tables.added"
