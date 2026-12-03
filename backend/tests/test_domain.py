import pytest
from collections import Counter


from app import catalog, domain


def preset(kind: str) -> list[str]:
    return next(p["dish_ids"] for p in catalog.PRESETS if p["kind"] == kind)


def preset_by_id(preset_id: str) -> list[str]:
    return next(p["dish_ids"] for p in catalog.PRESETS if p["id"] == preset_id)


def test_wedding_needs_even_dish_count():
    ids = list(preset("wedding"))[:7]
    errors = domain.validate_menu("wedding", ids)
    assert any("成双" in e for e in errors)
    assert not domain.validate_menu("wedding", preset("wedding"))


def test_funeral_rejects_auspicious_dishes():
    base = [d for d in preset("funeral") if d != "d04"] + ["d01"]
    errors = domain.validate_menu("funeral", base)
    assert any("喜庆" in e for e in errors)


def test_funeral_allows_fish():
    errors = domain.validate_menu("funeral", preset("funeral"))
    assert not errors


def test_head_is_first_hot_and_finale_is_last():
    order = domain.build_serve_order(preset("wedding"))
    assert catalog.DISH_BY_ID[order[0]].category == "cold"
    first_hot = next(d for d in order if catalog.DISH_BY_ID[d].category == "hot")
    assert catalog.DISH_BY_ID[first_hot].role == "head"
    assert catalog.DISH_BY_ID[order[-1]].role == "finale"


def test_fish_is_second_to_last():
    order = domain.build_serve_order(preset("wedding"))
    assert catalog.DISH_BY_ID[order[-2]].is_fish
    order = domain.build_serve_order(preset("funeral"))
    assert catalog.DISH_BY_ID[order[-2]].is_fish


def test_category_sequence():
    order = domain.build_serve_order(preset("wedding"))
    cats = [domain.CAT_ORDER.index(catalog.DISH_BY_ID[d].category) for d in order]
    assert cats == sorted(cats)


def test_two_heads_or_finales_rejected():
    ids = preset("wedding") + ["h02"]
    errors = domain.validate_menu("wedding", ids)
    assert any("头菜只能有一道" in e for e in errors)


def test_stove_count_from_steam_and_fry():
    st = domain.stove_requirement(preset("wedding"))
    assert st["stoves"] == (
        -(-st["steam_dishes"] // catalog.STEAM_PER_STOVE)
        + -(-st["fry_dishes"] // catalog.FRY_PER_STOVE)
    )


def test_restricted_tables_get_substitutes_and_every_dish_still_cooked():
    base = preset("wedding")
    rows = [{"table_no": 1, "restrictions": []}, {"table_no": 2, "restrictions": ["spicy"]}]
    counts, plans = domain.table_dish_counts(base, "wedding", rows)
    spicy_tables = sum(1 for d in base if "spicy" in catalog.DISH_BY_ID[d].tags)
    assert sum(counts.values()) == len(base) * 2
    replaced = plans[1]["replacements"]
    assert replaced, plans[1]
    for r in replaced:
        src = next(d for d in base if catalog.DISH_BY_ID[d].name == r["from"])
        assert "spicy" in catalog.DISH_BY_ID[src].tags
        dst = next(d for d in catalog.DISHES if d.name == r["to"])
        assert "spicy" not in dst.tags
        assert dst.id not in base  # 不跟本桌其它菜重样
    assert spicy_tables > 0


def test_same_restriction_swaps_consistently_and_never_duplicates():
    base = preset("wedding")
    rows = [
        {"table_no": 1, "restrictions": []},
        {"table_no": 2, "restrictions": ["spicy"]},
        {"table_no": 3, "restrictions": ["spicy"]},
    ]
    counts, plans = domain.table_dish_counts(base, "wedding", rows)
    m2, m3 = plans[1]["menu"], plans[2]["menu"]
    assert len(m2) == len(m3) == len(base)
    assert m2 == m3                    # 同样忌口的两桌换同样的菜，厨房少做一道新菜
    assert len(set(m2)) == len(m2)     # 换进来的菜也不能跟本桌原有菜重样
    # 统计按实际菜数走：每道菜的总桌数加起来等于桌数×菜数
    assert sum(counts.values()) == len(base) * 3


def test_purchase_rounds_up_per_market_unit():
    needs = {"chicken_whole": 1000, "fish_bass": 1000, "egg": 100}
    p = domain.build_purchase(needs)
    by = {i["ingredient_id"]: i for i in p["items"]}
    assert by["chicken_whole"]["purchase_qty"] == 1  # 一只 1250g 够
    assert by["fish_bass"]["purchase_qty"] == 2      # 一条 500g，两条
    assert by["egg"]["purchase_qty"] == 1            # 一板 1800g
    assert {m["market_id"] for m in p["markets"]} == {"M2", "M3"}


def test_prep_includes_reserve_tables():
    base = preset("wedding")
    rows = [{"table_no": i, "restrictions": []} for i in range(1, 21)]
    plan = domain.prep_plan(base, "wedding", rows, extra_tables=3)
    one_table = domain.needs_to_grams(Counter({base[0]: 1}))
    assert plan["reserve_tables"] == 3
    # 备料按 20 桌 + 3 桌余量，每道菜都多备了三桌
    assert plan["dish_usage"][catalog.DISH_BY_ID[base[0]].name]["reserve"] == 3
    assert all(v > 0 for v in one_table.values())


def test_restock_uses_stock_first_then_purchase():
    base = preset_by_id("wedding12")
    rows = [{"table_no": i, "restrictions": []} for i in range(1, 11)]
    prep = domain.prep_plan(base, "wedding", rows, extra_tables=3)
    one = domain.restock_plan(base, prep, 1, "wedding")
    assert one["fully_covered_by_stock"], one["purchase"]["items"]
    three = domain.restock_plan(base, prep, 3, "wedding")
    assert not three["purchase"]["items"]
    five = domain.restock_plan(base, prep, 5, "wedding")
    assert five["purchase"]["items"], "超了余量就该进补采购单"
    assert five["used_from_stock"]
