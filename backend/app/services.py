"""业务动作：接单、改单、加桌、上菜，以及实时推送。"""
from __future__ import annotations

import asyncio
import json
import random
import string
from datetime import datetime, timezone
from typing import Any

from . import catalog, db, domain


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


# ---------------------------------------------------------------- 推送
class Broker:
    """按宴席分组的内存订阅表。单进程 uvicorn 足够用。"""

    def __init__(self) -> None:
        self._rooms: dict[int, set[asyncio.Queue]] = {}
        self._lock = asyncio.Lock()

    async def join(self, banquet_id: int) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=64)
        async with self._lock:
            self._rooms.setdefault(banquet_id, set()).add(q)
        return q

    async def leave(self, banquet_id: int, q: asyncio.Queue) -> None:
        async with self._lock:
            room = self._rooms.get(banquet_id)
            if room:
                room.discard(q)
                if not room:
                    self._rooms.pop(banquet_id, None)

    async def publish(self, banquet_id: int, event: dict[str, Any]) -> None:
        async with self._lock:
            targets = list(self._rooms.get(banquet_id, ()))
        for q in targets:
            if q.full():
                try:
                    q.get_nowait()
                except asyncio.QueueEmpty:
                    pass
            try:
                q.put_nowait(event)
            except asyncio.QueueFull:
                pass

    def room_size(self, banquet_id: int) -> int:
        return len(self._rooms.get(banquet_id, ()))


broker = Broker()

# 同步路由跑在线程池里，推送要回到事件循环线程，所以启动时把主循环记下来
_loop: asyncio.AbstractEventLoop | None = None


def bind_loop(loop: asyncio.AbstractEventLoop) -> None:
    global _loop
    _loop = loop


def emit(banquet_id: int, event_type: str, payload: dict[str, Any]) -> None:
    """在请求处理里推送；投递到事件循环，不阻塞响应。"""
    event = {"type": event_type, "banquet_id": banquet_id, "at": now_iso(), "data": payload}
    loop = _loop
    if loop is None or loop.is_closed():
        return
    try:
        loop.call_soon_threadsafe(_dispatch, loop, banquet_id, event)
    except RuntimeError:
        return


def _dispatch(loop: asyncio.AbstractEventLoop, banquet_id: int, event: dict[str, Any]) -> None:
    loop.create_task(broker.publish(banquet_id, event))


# ---------------------------------------------------------------- 快照生成
def _code() -> str:
    return "".join(random.choices(string.ascii_lowercase + string.digits, k=8))


def _banquet_row(conn, banquet_id: int):
    row = conn.execute("SELECT * FROM banquets WHERE id=?", (banquet_id,)).fetchone()
    if row is None:
        raise domain.DomainError(["宴席不存在"], status_code=404)
    return row


def _menu_payload(dish_ids: list[str]) -> dict[str, Any]:
    order = domain.build_serve_order(dish_ids)
    groups: dict[str, list[str]] = {c: [] for c in domain.CAT_ORDER}
    for d in order:
        groups[catalog.DISH_BY_ID[d].category].append(d)
    return {
        "serve_order": order,
        "order_index": {d: i + 1 for i, d in enumerate(order)},
        "groups": [
            {"category": c, "label": catalog.CATEGORIES[c], "dish_ids": groups[c]}
            for c in domain.CAT_ORDER
        ],
    }


def build_prep(base_ids: list[str], kind: str, tables: int, extra_tables: int,
               overrides: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    rows = overrides or [
        {"table_no": i, "restrictions": []} for i in range(1, tables + 1)
    ]
    plan = domain.prep_plan(base_ids, kind, rows, extra_tables)
    plan["computed_tables"] = tables
    return plan


def _read_overrides(conn, banquet_id: int) -> dict[int, dict[str, Any]]:
    out: dict[int, dict[str, Any]] = {}
    for r in conn.execute(
        "SELECT table_no, restriction_keys, menu FROM table_overrides WHERE banquet_id=? ORDER BY table_no",
        (banquet_id,),
    ):
        out[r["table_no"]] = {
            "table_no": r["table_no"],
            "restrictions": db.json_list(r["restriction_keys"]),
            "menu": db.json_list(r["menu"]),
        }
    return out


def _served_map(conn, banquet_id: int) -> dict[int, dict[str, dict[str, Any]]]:
    out: dict[int, dict[str, dict[str, Any]]] = {}
    for r in conn.execute(
        "SELECT table_no, dish_id, served_at, served_by FROM servings WHERE banquet_id=? ORDER BY served_at",
        (banquet_id,),
    ):
        out.setdefault(r["table_no"], {})[r["dish_id"]] = {
            "served_at": r["served_at"],
            "served_by": r["served_by"],
        }
    return out


def banquet_detail(conn, banquet_id: int) -> dict[str, Any]:
    row = _banquet_row(conn, banquet_id)
    base_ids = db.json_list(row["dish_ids"])
    kind = row["kind"]
    base_tables = row["tables"]
    extra_tables = row["extra_tables"]
    total_tables = base_tables + extra_tables

    menu = _menu_payload(base_ids)
    serve_order: list[str] = menu["serve_order"]
    served = _served_map(conn, banquet_id)
    overrides = _read_overrides(conn, banquet_id)

    # 各桌菜单：1..base_tables 用备料快照（含忌口换菜），多出来的临时桌用标准菜单。
    # 每一次临时加桌都单独记了「从余量里取了多少」，重算采购时要扣掉，不能重复算。
    prep = json.loads(row["prep_snapshot"]) if row["prep_snapshot"] else None
    plan_by_no: dict[int, dict[str, Any]] = {}
    if prep:
        plan_by_no = {p["table_no"]: p for p in prep.get("table_plans", [])}

    tables_state = []
    for no in range(1, total_tables + 1):
        ov = overrides.get(no)
        if no <= base_tables and no in plan_by_no and plan_by_no[no].get("menu"):
            # 备料快照里的菜单已按上菜顺序排好（换菜就地替换），直接用
            ordered = list(plan_by_no[no]["menu"])
            restrictions = plan_by_no[no].get("restrictions", [])
            repl = plan_by_no[no].get("replacements", [])
            warns = plan_by_no[no].get("warnings", [])
        else:
            ordered = list(serve_order)
            restrictions = ov["restrictions"] if ov else []
            repl, warns = [], []
        total = len(ordered)
        done_map = served.get(no, {})
        # 「上到第几道」按连续进度算；中间漏上的也计入已上数
        progress = 0
        for i, d in enumerate(ordered, start=1):
            if d in done_map:
                progress = i
            else:
                break
        served_count = sum(1 for d in ordered if d in done_map)
        last_served = max(
            (done_map[d]["served_at"] for d in ordered if d in done_map), default=None
        )
        nxt = ordered[progress] if progress < total else None
        tables_state.append(
            {
                "table_no": no,
                "is_extra": no > base_tables,
                "restrictions": restrictions,
                "restriction_labels": [
                    catalog.RESTRICTION_BY_KEY[k]["label"]
                    for k in restrictions if k in catalog.RESTRICTION_BY_KEY
                ],
                "menu": ordered,
                "total_dishes": total,
                "served_count": served_count,
                "progress": progress,
                "next_dish": nxt,
                "next_dish_name": catalog.DISH_BY_ID[nxt].name if nxt else None,
                "last_served_at": last_served,
                "done": total > 0 and served_count >= total,
                "served_dish_ids": [d for d in ordered if d in done_map],
                "replacements": repl,
                "warnings": warns,
            }
        )

    per_dish = []
    all_dishes = list(serve_order)
    index = dict(menu["order_index"])
    for t in tables_state:
        for d in t["menu"]:
            if d not in all_dishes:
                all_dishes.append(d)  # 忌口桌换进来的菜也进总进度
    for d in all_dishes:
        hit = [t for t in tables_state if d in t["menu"]]
        done = [t for t in hit if d in t["served_dish_ids"]]
        per_dish.append(
            {
                "dish_id": d,
                "name": catalog.DISH_BY_ID[d].name,
                "category": catalog.DISH_BY_ID[d].category,
                "category_label": catalog.CATEGORIES[catalog.DISH_BY_ID[d].category],
                "in_base_menu": d in serve_order,
                "order_index": index.get(d),
                "tables_done": len(done),
                "tables_total": len(hit),
            }
        )

    total_doses = sum(t["total_dishes"] for t in tables_state)
    served_doses = sum(t["served_count"] for t in tables_state)
    extra_list = [
        {
            "id": r["id"],
            "tables": r["tables"],
            "created_at": r["created_at"],
            "purchase": json.loads(r["purchase_snapshot"]),
        }
        for r in conn.execute(
            "SELECT id, tables, purchase_snapshot, created_at FROM extra_orders WHERE banquet_id=? ORDER BY id",
            (banquet_id,),
        )
    ]

    return {
        "id": row["id"],
        "code": row["code"],
        "host_name": row["host_name"],
        "kind": kind,
        "kind_label": "喜宴" if kind == "wedding" else "白事",
        "event_date": row["event_date"],
        "address": row["address"],
        "tables": base_tables,
        "base_tables": row["base_tables"],
        "extra_tables": extra_tables,
        "total_tables": total_tables,
        "status": row["status"],
        "head_chef_note": row["head_chef_note"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "base_menu": base_ids,
        "menu": menu,
        "stoves": domain.stove_requirement(base_ids),
        "prep": prep,
        "extra_orders": extra_list,
        "tables_state": tables_state,
        "serving_stats": {
            "total_doses": total_doses,
            "served_doses": served_doses,
            "tables_done": sum(1 for t in tables_state if t["done"]),
            "tables_total": total_tables,
            "per_dish": per_dish,
        },
    }


# ---------------------------------------------------------------- 接单与改单
def day_stove_usage(conn, event_date: str) -> int:
    used = 0
    for r in conn.execute(
        "SELECT dish_ids FROM banquets WHERE event_date=? AND status NOT IN ('draft','cancelled')",
        (event_date,),
    ):
        used += domain.stove_requirement(db.json_list(r["dish_ids"]))["stoves"]
    return used


def create_banquet(conn, payload: dict[str, Any]) -> dict[str, Any]:
    event_date = domain.parse_iso_date(payload["event_date"])
    kind = payload["kind"]
    errors = domain.validate_menu(kind, payload["dish_ids"])
    tables = domain.normalize_tables(int(payload["tables"]))
    if not str(payload.get("host_name", "")).strip():
        errors.append("主家姓名不能为空")
    stoves = domain.stove_requirement(payload["dish_ids"])
    avail = domain.availability_message(event_date, day_stove_usage(conn, event_date), stoves["stoves"])
    if avail:
        errors.append(avail)
    if errors:
        raise domain.DomainError(errors)

    base_ids = domain.build_serve_order(payload["dish_ids"])
    extra_tables = 0  # 临时加桌单独记，备料余量走 prep 的 reserve_tables
    table_map: dict[int, list[str]] = {}
    for t in payload.get("tables_detail") or []:
        no = int(t["table_no"])
        if no < 1 or no > tables:
            raise domain.DomainError([f"桌号 {no} 超出 1..{tables}"])
        table_map[no] = domain.validate_restriction_keys(t.get("restrictions") or [])
    rows = [{"table_no": no, "restrictions": table_map.get(no, [])}
            for no in range(1, tables + 1)]
    prep = build_prep(base_ids, kind, tables, catalog.RESERVE_TABLES, rows)
    ts = now_iso()
    code = _code()
    conn.execute(
        """INSERT INTO banquets (code, host_name, kind, event_date, address, tables, extra_tables,
           base_tables, dish_ids, status, prep_snapshot, created_at, updated_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            code, str(payload["host_name"]).strip(), kind, event_date,
            str(payload.get("address", "")).strip(), tables, extra_tables, tables,
            json.dumps(base_ids, ensure_ascii=False), "placed",
            json.dumps(prep, ensure_ascii=False), ts, ts,
        ),
    )
    banquet_id = conn.execute("SELECT last_insert_rowid() AS i").fetchone()["i"]
    for plan in prep["table_plans"]:
        conn.execute(
            "INSERT INTO table_overrides (banquet_id, table_no, restriction_keys, menu) VALUES (?,?,?,?)",
            (banquet_id, plan["table_no"],
             json.dumps(plan["restrictions"], ensure_ascii=False),
             json.dumps(plan["menu"], ensure_ascii=False)),
        )
    detail = banquet_detail(conn, banquet_id)
    emit(banquet_id, "banquet.created", {"banquet": detail})
    return detail


def list_banquets(conn, event_date: str | None = None) -> list[dict[str, Any]]:
    sql = "SELECT * FROM banquets"
    args: tuple = ()
    if event_date:
        sql += " WHERE event_date=?"
        args = (event_date,)
    sql += " ORDER BY event_date, id"
    out = []
    for row in conn.execute(sql, args):
        base_ids = db.json_list(row["dish_ids"])
        out.append(
            {
                "id": row["id"],
                "code": row["code"],
                "host_name": row["host_name"],
                "kind": row["kind"],
                "kind_label": "喜宴" if row["kind"] == "wedding" else "白事",
                "event_date": row["event_date"],
                "address": row["address"],
                "tables": row["tables"],
                "extra_tables": row["extra_tables"],
                "status": row["status"],
                "stoves": domain.stove_requirement(base_ids)["stoves"],
                "dish_count": len(base_ids),
            }
        )
    return out


def day_schedule(conn, event_date: str) -> dict[str, Any]:
    items = []
    used = 0
    for row in conn.execute(
        "SELECT * FROM banquets WHERE event_date=? AND status NOT IN ('draft','cancelled') ORDER BY id",
        (event_date,),
    ):
        st = domain.stove_requirement(db.json_list(row["dish_ids"]))
        used += st["stoves"]
        items.append(
            {
                "id": row["id"],
                "code": row["code"],
                "host_name": row["host_name"],
                "kind": row["kind"],
                "tables": row["tables"] + row["extra_tables"],
                "stoves": st["stoves"],
                "steam_dishes": st["steam_dishes"],
                "fry_dishes": st["fry_dishes"],
            }
        )
    return {
        "date": event_date,
        "inventory": catalog.STOVE_INVENTORY,
        "used": used,
        "free": catalog.STOVE_INVENTORY - used,
        "banquets": items,
    }


def update_banquet(conn, banquet_id: int, payload: dict[str, Any]) -> dict[str, Any]:
    """厨师长改单：改桌数、忌口、备注。回写备料快照。"""
    row = _banquet_row(conn, banquet_id)
    base_ids = db.json_list(row["dish_ids"])
    kind = row["kind"]
    tables = domain.normalize_tables(int(payload.get("tables", row["tables"])))
    incoming = payload.get("tables_detail") or []
    if not isinstance(incoming, list):
        raise domain.DomainError(["tables_detail 格式不对"])

    table_map: dict[int, list[str]] = {}
    for t in incoming:
        try:
            no = int(t["table_no"])
        except (KeyError, TypeError, ValueError):
            raise domain.DomainError(["tables_detail 里桌号不对"])
        if no < 1 or no > tables:
            raise domain.DomainError([f"桌号 {no} 超出 1..{tables}"])
        keys = domain.validate_restriction_keys(t.get("restrictions") or [])
        table_map[no] = keys

    rows = [{"table_no": no, "restrictions": table_map.get(no, [])} for no in range(1, tables + 1)]
    prep = build_prep(base_ids, kind, tables, catalog.RESERVE_TABLES, rows)
    note = str(payload.get("head_chef_note", row["head_chef_note"]))
    ts = now_iso()
    conn.execute(
        "UPDATE banquets SET tables=?, prep_snapshot=?, head_chef_note=?, updated_at=? WHERE id=?",
        (tables, json.dumps(prep, ensure_ascii=False), note, ts, banquet_id),
    )
    conn.execute("DELETE FROM table_overrides WHERE banquet_id=?", (banquet_id,))
    for p in prep["table_plans"]:
        conn.execute(
            "INSERT INTO table_overrides (banquet_id, table_no, restriction_keys, menu) VALUES (?,?,?,?)",
            (banquet_id, p["table_no"], json.dumps(p["restrictions"], ensure_ascii=False),
             json.dumps(p["menu"], ensure_ascii=False)),
        )
    detail = banquet_detail(conn, banquet_id)
    emit(banquet_id, "prep.updated", {"prep": prep, "tables": detail["total_tables"]})
    return detail


def consumed_reserve(conn, banquet_id: int) -> dict[str, float]:
    """前面几次加桌已经从备料余量里取走的克数。"""
    consumed: dict[str, float] = {}
    for r in conn.execute(
        "SELECT purchase_snapshot FROM extra_orders WHERE banquet_id=?", (banquet_id,)
    ):
        snap = json.loads(r["purchase_snapshot"])
        for ing_id, grams in (snap.get("consumed_from_stock") or {}).items():
            consumed[ing_id] = consumed.get(ing_id, 0.0) + float(grams)
    return consumed


def add_extra_tables(conn, banquet_id: int, payload: dict[str, Any]) -> dict[str, Any]:
    """临时加桌：先用备料单余量，不够的进补采购单。"""
    row = _banquet_row(conn, banquet_id)
    base_ids = db.json_list(row["dish_ids"])
    kind = row["kind"]
    try:
        added = int(payload.get("tables", 0))
    except (TypeError, ValueError):
        raise domain.DomainError(["加桌数要是整数"])
    if added < 1:
        raise domain.DomainError(["加桌数至少为 1"])
    prep = json.loads(row["prep_snapshot"]) if row["prep_snapshot"] else build_prep(
        base_ids, kind, row["tables"], catalog.RESERVE_TABLES
    )
    restock = domain.restock_plan(base_ids, prep, added, kind, consumed_reserve(conn, banquet_id))
    ts = now_iso()
    conn.execute(
        "INSERT INTO extra_orders (banquet_id, tables, purchase_snapshot, created_at) VALUES (?,?,?,?)",
        (banquet_id, added, json.dumps(restock, ensure_ascii=False), ts),
    )
    conn.execute("UPDATE banquets SET extra_tables=extra_tables+?, updated_at=? WHERE id=?",
                 (added, ts, banquet_id))
    detail = banquet_detail(conn, banquet_id)
    emit(banquet_id, "tables.added", {
        "added": added, "restock": restock, "stats": detail["serving_stats"],
        "total_tables": detail["total_tables"],
    })
    return detail


# ---------------------------------------------------------------- 出菜
def _check_serving_input(conn, banquet_id: int, payload: dict[str, Any]):
    row = _banquet_row(conn, banquet_id)
    try:
        table_no = int(payload["table_no"])
    except (KeyError, TypeError, ValueError):
        raise domain.DomainError(["桌号不对"])
    total = row["tables"] + row["extra_tables"]
    if table_no < 1 or table_no > total:
        raise domain.DomainError([f"桌号要在 1 到 {total} 之间"])
    dish_id = payload.get("dish_id")
    detail = banquet_detail(conn, banquet_id)
    state = next((t for t in detail["tables_state"] if t["table_no"] == table_no), None)
    if state is None:
        raise domain.DomainError(["桌号不存在"])
    if dish_id not in state["menu"]:
        raise domain.DomainError(["这道菜不在这桌的菜单里（忌口桌按换菜后的菜单上）"])
    return row, table_no, dish_id


def mark_served(conn, banquet_id: int, payload: dict[str, Any]) -> dict[str, Any]:
    _, table_no, dish_id = _check_serving_input(conn, banquet_id, payload)
    served_by = str(payload.get("served_by", ""))[:40]
    ts = now_iso()
    conn.execute(
        """INSERT INTO servings (banquet_id, table_no, dish_id, served_at, served_by)
           VALUES (?,?,?,?,?) ON CONFLICT(banquet_id, table_no, dish_id) DO NOTHING""",
        (banquet_id, table_no, dish_id, ts, served_by),
    )
    detail = banquet_detail(conn, banquet_id)
    state = next((t for t in detail["tables_state"] if t["table_no"] == table_no), None)
    emit(banquet_id, "serving.marked", {
        "table_no": table_no, "dish_id": dish_id, "dish_name": catalog.DISH_BY_ID[dish_id].name,
        "table": state, "stats": detail["serving_stats"],
    })
    return detail


def unmark_served(conn, banquet_id: int, table_no: int, dish_id: str) -> dict[str, Any]:
    _banquet_row(conn, banquet_id)
    conn.execute(
        "DELETE FROM servings WHERE banquet_id=? AND table_no=? AND dish_id=?",
        (banquet_id, table_no, dish_id),
    )
    detail = banquet_detail(conn, banquet_id)
    state = next((t for t in detail["tables_state"] if t["table_no"] == table_no), None)
    emit(banquet_id, "serving.unmarked", {
        "table_no": table_no, "dish_id": dish_id, "table": state, "stats": detail["serving_stats"],
    })
    return detail


def advance_table(conn, banquet_id: int, payload: dict[str, Any]) -> dict[str, Any]:
    """帮工点「下一道」：按该桌顺序自动找下一道未上的菜。"""
    detail = banquet_detail(conn, banquet_id)
    try:
        table_no = int(payload["table_no"])
    except (KeyError, TypeError, ValueError):
        raise domain.DomainError(["桌号不对"])
    state = next((t for t in detail["tables_state"] if t["table_no"] == table_no), None)
    if state is None:
        raise domain.DomainError(["桌号不存在"])
    if not state["next_dish"]:
        return detail
    return mark_served(conn, banquet_id, {
        "table_no": table_no, "dish_id": state["next_dish"],
        "served_by": payload.get("served_by", ""),
    })


def update_status(conn, banquet_id: int, status: str) -> dict[str, Any]:
    if status not in ("placed", "cooking", "serving", "done", "cancelled"):
        raise domain.DomainError(["状态只能是 placed/cooking/serving/done/cancelled"])
    _banquet_row(conn, banquet_id)
    conn.execute("UPDATE banquets SET status=?, updated_at=? WHERE id=?",
                 (status, now_iso(), banquet_id))
    detail = banquet_detail(conn, banquet_id)
    emit(banquet_id, "banquet.status", {"status": status, "banquet_id": banquet_id})
    return detail
