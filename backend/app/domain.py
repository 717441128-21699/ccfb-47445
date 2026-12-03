"""宴席规则：菜单校验、上菜顺序、灶口、备料、采购、加桌补菜。

地方规矩：
* 喜宴菜数成双；头菜固定在热菜第一道，压轴固定在甜品最后一道。
* 白事不出寓意喜庆的菜。
* 鱼留到倒数第二道（压轴仍是最末一道），取「年年有余」。
* 上菜顺序：凉菜 → 热菜 → 汤菜 → 甜品。
* 忌口桌单独换菜，同桌桌号合并计算。
* 灶口按菜单里蒸菜、炒菜的道数估：每口灶同时管 2 道蒸菜、3 道炒菜。
"""
from __future__ import annotations

import math
from collections import Counter
from datetime import date
from typing import Any, Iterable

from . import catalog

CAT_ORDER = ("cold", "hot", "soup", "dessert")
CANCELLED_STATUSES = ("draft", "cancelled")


class DomainError(Exception):
    def __init__(self, messages: list[str], status_code: int = 400):
        super().__init__("; ".join(messages))
        self.messages = messages
        self.status_code = status_code


def _dish_ids_checked(dish_ids: Iterable[str]) -> list[str]:
    ids = [d for d in dish_ids]
    errors: list[str] = []
    unknown = [d for d in ids if d not in catalog.DISH_BY_ID]
    if unknown:
        errors.append("菜单里有不认识的菜：" + "、".join(unknown))
    dupes = [d for d, n in Counter(ids).items() if n > 1]
    if dupes:
        errors.append("同一道菜重复点了：" + "、".join(catalog.DISH_BY_ID[d].name for d in dupes if d in catalog.DISH_BY_ID))
    if not ids:
        errors.append("菜单不能为空")
    if errors:
        raise DomainError(errors)
    return ids


def _role_dishes(dish_ids: list[str], role: str) -> list[str]:
    return [d for d in dish_ids if catalog.DISH_BY_ID[d].role == role]


def base_dish_counts(dish_ids: list[str]) -> dict[str, int]:
    return {c: sum(1 for d in dish_ids if catalog.DISH_BY_ID[d].category == c) for c in CAT_ORDER}


def build_serve_order(dish_ids: Iterable[str]) -> list[str]:
    """按类排定上菜顺序，头菜热菜第一、压轴甜品最末、鱼倒数第二。"""
    ids = list(dish_ids)
    by_cat: dict[str, list[str]] = {c: [] for c in CAT_ORDER}
    for d in ids:
        by_cat[catalog.DISH_BY_ID[d].category].append(d)
    for c in CAT_ORDER:
        by_cat[c].sort(key=lambda x: catalog.DISH_BY_ID[x].sort)

    # 头菜挪到热菜最前，压轴挪到甜品最末
    heads = [d for d in by_cat["hot"] if catalog.DISH_BY_ID[d].role == "head"]
    if heads:
        head = heads[0]
        by_cat["hot"] = [head] + [d for d in by_cat["hot"] if d != head]
    finales = [d for d in by_cat["dessert"] if catalog.DISH_BY_ID[d].role == "finale"]
    if finales:
        finale = finales[-1]
        by_cat["dessert"] = [d for d in by_cat["dessert"] if d != finale] + [finale]

    order = [d for c in CAT_ORDER for d in by_cat[c]]

    fish = [d for d in order if catalog.DISH_BY_ID[d].is_fish]
    if fish and len(order) >= 3:
        fish_dish = fish[0]
        order.remove(fish_dish)
        order.insert(len(order) - 1, fish_dish)
    return order


def stove_requirement(dish_ids: Iterable[str]) -> dict[str, Any]:
    """按菜单蒸、炒的道数估灶口。"""
    steam = sum(1 for d in dish_ids if catalog.DISH_BY_ID[d].cooking == "steam")
    fry = sum(1 for d in dish_ids if catalog.DISH_BY_ID[d].cooking == "fry")
    stew = sum(1 for d in dish_ids if catalog.DISH_BY_ID[d].cooking in ("simmer", "cold"))
    stoves = max(
        1,
        math.ceil(steam / catalog.STEAM_PER_STOVE) + math.ceil(fry / catalog.FRY_PER_STOVE),
    )
    return {
        "steam_dishes": steam,
        "fry_dishes": fry,
        "other_dishes": stew,
        "stoves": stoves,
    }


def validate_menu(kind: str, dish_ids: Iterable[str]) -> list[str]:
    """返回阻断性问题；无问题则返回空列表。"""
    ids = _dish_ids_checked(dish_ids)
    errors: list[str] = []
    if kind not in ("wedding", "funeral"):
        errors.append("宴席类型只能是喜宴（wedding）或白事（funeral）")
    counts = base_dish_counts(ids)
    for cat, n in counts.items():
        if n == 0:
            errors.append(f"菜单至少要有一道{catalog.CATEGORIES[cat]}")

    heads = _role_dishes(ids, "head")
    finales = _role_dishes(ids, "finale")
    if not heads:
        errors.append("菜单缺头菜（当地规矩头菜固定上第一道）")
    if len(heads) > 1:
        errors.append("头菜只能有一道：" + "、".join(catalog.DISH_BY_ID[d].name for d in heads))
    if not finales:
        errors.append("菜单缺压轴菜（当地规矩压轴固定上最后一道）")
    if len(finales) > 1:
        errors.append("压轴菜只能有一道：" + "、".join(catalog.DISH_BY_ID[d].name for d in finales))

    if not any(catalog.DISH_BY_ID[d].is_fish for d in ids):
        errors.append("菜单要有鱼，留到倒数第二道上取年年有余")

    if kind == "wedding":
        if len(ids) % 2 != 0:
            errors.append(f"喜宴菜数要成双，现在是 {len(ids)} 道单数")
        if len(ids) < 8:
            errors.append("喜宴至少八道菜")
    else:
        festive = [catalog.DISH_BY_ID[d].name for d in ids if catalog.DISH_BY_ID[d].auspicious]
        if festive:
            errors.append("白事宴席不能上寓意喜庆的菜：" + "、".join(festive))
    return errors


def menu_warnings(kind: str, dish_ids: Iterable[str]) -> list[str]:
    """不阻断接单、但厨师长该看一眼的提醒。"""
    ids = [d for d in dish_ids if d in catalog.DISH_BY_ID]
    warnings: list[str] = []
    order = build_serve_order(ids)
    if not order:
        return warnings
    fish_pos = next((i for i, d in enumerate(order) if catalog.DISH_BY_ID[d].is_fish), None)
    if fish_pos is not None and fish_pos != len(order) - 2:
        warnings.append("鱼已按规矩调到倒数第二道，请确认压轴菜仍是最后一道")
    desserts = [d for d in order if catalog.DISH_BY_ID[d].category == "dessert"]
    if len(desserts) > 2:
        warnings.append(f"甜品有 {len(desserts)} 道，鱼插在甜品之间，上菜时按出菜页的顺序走")
    soups = [d for d in order if catalog.DISH_BY_ID[d].category == "soup"]
    if len(soups) == 0:
        warnings.append("菜单没有汤菜")
    if kind == "wedding" and len(ids) < 12:
        warnings.append("喜宴十二道以下算小场，确认主家没意见")
    return warnings


def normalize_tables(tables: int) -> int:
    if not isinstance(tables, int) or tables < 1:
        raise DomainError(["桌数至少为 1"])
    if tables > 200:
        raise DomainError(["桌数超过 200，请拆成两场"])
    return tables


def validate_restriction_keys(keys: Iterable[str]) -> list[str]:
    unknown = [k for k in keys if k not in catalog.RESTRICTION_BY_KEY]
    if unknown:
        raise DomainError(["不认识的忌口：" + "、".join(unknown)])
    return list(dict.fromkeys(keys))


def forbidden_tags(restriction_keys: Iterable[str]) -> set[str]:
    tags: set[str] = set()
    for k in restriction_keys:
        tags.update(catalog.RESTRICTION_BY_KEY[k]["tags"])
    return tags


# 换菜时允许跨类补位，但尽量别跨太远：热菜宁可补汤菜，也不拿甜品顶上
_NEAREST_CATEGORY = {
    "cold": ("cold", "hot", "soup", "dessert"),
    "hot": ("hot", "soup", "cold", "dessert"),
    "soup": ("soup", "hot", "cold", "dessert"),
    "dessert": ("dessert", "soup", "cold", "hot"),
}


def choose_substitute(dish_id: str, forbidden: set[str], in_use: set[str], kind: str) -> str | None:
    """为忌口桌找替换菜：不碰忌口、不重样、白事不选喜庆菜。

    头菜、压轴的位置是当地规矩钉死的，只能换同样角色的菜；
    普通菜先在同一类里换（凉换凉、汤换汤），同类换不出再跨类找。
    """
    dish = catalog.DISH_BY_ID[dish_id]

    def ok(d: catalog.Dish) -> bool:
        return (
            d.id not in in_use
            and not (set(d.tags) & forbidden)
            and (kind != "funeral" or not d.auspicious)
        )

    if dish.role in ("head", "finale"):
        candidates = [d for d in catalog.DISHES if d.role == dish.role and ok(d)]
        return candidates[0].id if candidates else None

    # 先同类换同类；同类换不出（比如忌辣时凉菜几乎都带辣），按「离哪类近先补哪类」的顺序找
    for cat in _NEAREST_CATEGORY[dish.category]:
        pool = [d for d in catalog.DISHES if d.category == cat and d.role == "normal" and ok(d)]
        if pool:
            return pool[0].id
    return None


def effective_menu(
    base_ids: list[str], restriction_keys: list[str], kind: str, reserved: set[str] | None = None
) -> tuple[dict[str, str | None], list[str]]:
    """返回 (替换表 {原菜: 替换菜或 None}, 警告)。

    None 表示没找到替换菜，只能保留原菜，由厨师长人工处理。
    """
    forbidden = forbidden_tags(restriction_keys)
    if not forbidden:
        return {}, []
    used = set(base_ids) | (reserved or set())
    replacements: dict[str, str | None] = {}
    warnings: list[str] = []
    for d in base_ids:
        if d in replacements:
            continue
        if set(catalog.DISH_BY_ID[d].tags) & forbidden:
            sub = choose_substitute(d, forbidden, used, kind)
            replacements[d] = sub
            if sub:
                used.add(sub)
                if catalog.DISH_BY_ID[sub].category != catalog.DISH_BY_ID[d].category:
                    warnings.append(
                        f"忌口桌的「{catalog.DISH_BY_ID[d].name}」同类换不出，改从"
                        f"{catalog.CATEGORIES[catalog.DISH_BY_ID[sub].category]}里补「{catalog.DISH_BY_ID[sub].name}」"
                    )
            else:
                warnings.append(f"忌口桌没找到能替换「{catalog.DISH_BY_ID[d].name}」的菜，请厨师长人工调整")
    return replacements, warnings


def table_dish_counts(
    base_ids: list[str], kind: str, table_rows: list[dict[str, Any]]
) -> tuple[Counter, list[dict[str, Any]]]:
    """统计每道菜实际要备多少桌，同时给出各桌换菜方案。"""
    counts: Counter = Counter()
    plans: list[dict[str, Any]] = []
    for row in table_rows:
        keys = row.get("restrictions") or []
        repl, warns = effective_menu(base_ids, keys, kind, reserved=set(base_ids))
        chosen: list[str] = []
        for d in base_ids:
            if d in repl and repl[d]:
                chosen.append(repl[d])  # type: ignore[arg-type]
            else:
                chosen.append(d)
        counts.update(chosen)
        plans.append(
            {
                "table_no": row["table_no"],
                "restrictions": keys,
                "menu": chosen,
                "replacements": [
                    {
                        "from": catalog.DISH_BY_ID[d].name,
                        "to": catalog.DISH_BY_ID[s].name,
                    }
                    for d, s in repl.items() if s
                ],
                "warnings": warns,
            }
        )
    return counts, plans


def _round_up(value: float, step: float) -> float:
    if step <= 0:
        return value
    return math.ceil(round(value / step, 6)) * step


def needs_to_grams(dish_counts: Counter, extra_tables: int = 0) -> dict[str, float]:
    """按桌数把每道菜折成各原料克数（含损耗）。extra_tables 只按标准菜单加。"""
    needs: dict[str, float] = {}
    for dish_id, tables in dish_counts.items():
        dish = catalog.DISH_BY_ID[dish_id]
        for ing_id, grams in dish.ingredients:
            need = grams * (tables + extra_tables)
            needs[ing_id] = needs.get(ing_id, 0.0) + need
    for ing_id in needs:
        ing = catalog.INGREDIENT_BY_ID[ing_id]
        needs[ing_id] *= 1 + ing.loss_pct
    return needs


def grams_to_purchase(need_grams: float, ing_id: str) -> dict[str, Any]:
    """按采购单位向上取整。"""
    ing = catalog.INGREDIENT_BY_ID[ing_id]
    raw = need_grams / ing.grams_per_unit
    qty = _round_up(raw, ing.step)
    qty = round(qty, 3)
    unit_price = catalog.PRICE_CENTS.get(ing_id, 0)
    return {
        "ingredient_id": ing_id,
        "name": ing.name,
        "market_id": ing.market_id,
        "market_name": catalog.MARKET_BY_ID[ing.market_id]["name"],
        "need_grams": round(need_grams, 1),
        "purchase_unit": ing.purchase_unit,
        "purchase_qty": qty,
        "purchased_grams": round(qty * ing.grams_per_unit, 1),
        "unit_price_cents": unit_price,
        "cost_cents": int(round(qty * unit_price)),
        "note": ing.note,
    }


def build_purchase(need_grams: dict[str, float]) -> dict[str, Any]:
    items = [grams_to_purchase(g, i) for i, g in need_grams.items() if g > 0]
    items.sort(key=lambda x: (x["market_id"], x["name"]))
    markets: dict[str, dict[str, Any]] = {}
    for it in items:
        m = markets.setdefault(
            it["market_id"],
            {
                "market_id": it["market_id"],
                "market_name": it["market_name"],
                "specialty": catalog.MARKET_BY_ID[it["market_id"]]["specialty"],
                "items": [],
                "cost_cents": 0,
            },
        )
        m["items"].append(it)
        m["cost_cents"] += it["cost_cents"]
    total = sum(it["cost_cents"] for it in items)
    return {
        "items": items,
        "markets": list(markets.values()),
        "cost_cents": total,
        "item_count": len(items),
    }


def prep_plan(
    base_ids: list[str], kind: str, table_rows: list[dict[str, Any]], extra_tables: int
) -> dict[str, Any]:
    counts, plans = table_dish_counts(base_ids, kind, table_rows)
    reserve_counts = Counter({d: extra_tables for d in base_ids}) if extra_tables else Counter()
    needs = needs_to_grams(counts + reserve_counts)
    purchase = build_purchase(needs)
    warnings = [w for p in plans for w in p["warnings"]]
    return {
        "table_plans": plans,
        "dish_counts": dict(counts),
        "reserve_tables": extra_tables,
        "purchase": purchase,
        "warnings": warnings,
        "dish_usage": {
            catalog.DISH_BY_ID[d].name: {
                "tables": counts.get(d, 0),
                "reserve": extra_tables,
            }
            for d in base_ids
        },
    }


def restock_plan(
    base_ids: list[str],
    prep: dict[str, Any],
    added_tables: int,
    kind: str,
    already_consumed: dict[str, float] | None = None,
) -> dict[str, Any]:
    """临时加桌：先用备料单余量，不够的才进补采购单。

    already_consumed 是前面几次加桌已经从余量里取走的克数，不能重复算。
    """
    if added_tables < 1:
        raise DomainError(["加桌数至少为 1"])
    need_add = needs_to_grams(Counter({d: added_tables for d in base_ids}))
    # 余量 = 已采购量 - 按实际开席桌数的理论用量 - 之前加桌已经用掉的
    stock: dict[str, float] = {}
    for it in prep["purchase"]["items"]:
        stock[it["ingredient_id"]] = it["purchased_grams"]
    base_counts, _ = table_dish_counts(base_ids, kind, prep["table_plans"])
    base_need = needs_to_grams(base_counts)
    consumed = already_consumed or {}
    shortage: dict[str, float] = {}
    used_from_stock: dict[str, float] = {}
    for ing_id, grams in need_add.items():
        on_hand = max(
            0.0,
            stock.get(ing_id, 0.0) - base_need.get(ing_id, 0.0) - consumed.get(ing_id, 0.0),
        )
        take = min(on_hand, grams)
        used_from_stock[ing_id] = round(take, 1)
        if grams - take > 1e-6:
            shortage[ing_id] = grams - take
    purchase = build_purchase(shortage)
    return {
        "added_tables": added_tables,
        "consumed_from_stock": {i: g for i, g in used_from_stock.items() if g > 0},
        "used_from_stock": [
            {"ingredient_id": i, "name": catalog.INGREDIENT_BY_ID[i].name, "grams": g}
            for i, g in used_from_stock.items() if g > 0
        ],
        "shortage_items": [
            {"ingredient_id": i, "name": catalog.INGREDIENT_BY_ID[i].name, "grams": round(g, 1)}
            for i, g in shortage.items()
            if g > 0
        ],
        "shortage_grams": {catalog.INGREDIENT_BY_ID[i].name: round(g, 1) for i, g in shortage.items()},
        "purchase": purchase,
        "fully_covered_by_stock": not purchase["items"],
    }


def availability_message(date_str: str, used_stoves: int, new_stoves: int) -> str | None:
    if used_stoves + new_stoves > catalog.STOVE_INVENTORY:
        return (
            f"{date_str} 班子的灶口只够 {catalog.STOVE_INVENTORY} 口，"
            f"当天已排 {used_stoves} 口，这场要 {new_stoves} 口，排不下"
        )
    return None


def parse_iso_date(value: str) -> str:
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError as exc:
        raise DomainError(["日期格式要 YYYY-MM-DD"]) from exc
