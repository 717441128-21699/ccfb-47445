"""川渝坝坝宴菜品、用料与市场标准。

所有用量都是「每桌（10 人）」的克数。采购按每家市场的包装单位取整。
这份数据是班子自己多年摸索出来的估算标准，正式接单时由厨师长复核。
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Ingredient:
    id: str
    name: str
    purchase_unit: str        # kg / 只 / 条 / 板 / 袋 / 瓶 / 桶 / 把
    grams_per_unit: float      # 一个采购单位折合多少克
    step: float                # 下单步长，如 0.5 kg、1 只
    market_id: str
    loss_pct: float = 0.0      # 择洗、缩水损耗
    note: str = ""


@dataclass(frozen=True)
class Dish:
    id: str
    name: str
    category: str              # cold / hot / soup / dessert
    cooking: str               # cold / steam / fry / simmer
    role: str = "normal"       # head / finale / normal
    auspicious: bool = False   # 寓意喜庆
    is_fish: bool = False
    tags: tuple[str, ...] = ()  # beef pork chicken fish seafood spicy peanut egg cilantro vegetarian sweet offal
    price_cents: int = 0
    sort: int = 0
    ingredients: tuple[tuple[str, float], ...] = ()  # (ingredient_id, g/桌)


MARKETS = [
    {"id": "M1", "name": "城北农贸市场", "specialty": "猪肉、牛肉、下水"},
    {"id": "M2", "name": "江边水产市场", "specialty": "活禽、鲜鱼、虾"},
    {"id": "M3", "name": "南门蔬菜市场", "specialty": "时蔬、葱姜蒜、豆腐、鸡蛋"},
    {"id": "M4", "name": "老街干货调料市场", "specialty": "干货、调料、粮油"},
]

INGREDIENTS: list[Ingredient] = [
    Ingredient("pork_belly", "五花肉", "kg", 1000, 0.5, "M1", 0.03),
    Ingredient("pork_three", "三线肉", "kg", 1000, 0.5, "M1", 0.03),
    Ingredient("pork_rib", "猪排骨", "kg", 1000, 0.5, "M1", 0.03),
    Ingredient("pork_elbow", "猪肘子", "kg", 1000, 0.5, "M1", 0.03),
    Ingredient("pork_ear", "猪耳朵", "kg", 1000, 0.5, "M1", 0.03),
    Ingredient("pork_tripe", "猪肚", "kg", 1000, 0.5, "M1", 0.03),
    Ingredient("pork_cured", "腊肉", "kg", 1000, 0.5, "M1", 0.02),
    Ingredient("beef", "牛肉", "kg", 1000, 0.5, "M1", 0.03),
    Ingredient("duck_blood", "鸭血", "kg", 1000, 0.5, "M1", 0.02),
    Ingredient("chicken_whole", "三黄鸡（整只）", "只", 1250, 1, "M2", 0.0),
    Ingredient("chicken", "鸡肉", "kg", 1000, 0.5, "M2", 0.03),
    Ingredient("fish_bass", "鲈鱼", "条", 500, 1, "M2", 0.0),
    Ingredient("fish_carp", "草鱼", "条", 1000, 1, "M2", 0.0),
    Ingredient("shrimp", "鲜虾", "kg", 1000, 0.5, "M2", 0.05),
    Ingredient("tofu", "胆水豆腐", "kg", 1000, 0.5, "M3", 0.02),
    Ingredient("egg", "鸡蛋", "板", 1800, 1, "M3", 0.02, "一板 30 枚"),
    Ingredient("green_bean", "四季豆", "kg", 1000, 0.5, "M3", 0.08),
    Ingredient("cucumber", "黄瓜", "kg", 1000, 0.5, "M3", 0.08),
    Ingredient("celtuce", "折耳根", "kg", 1000, 0.5, "M3", 0.08),
    Ingredient("winter_melon", "冬瓜", "kg", 1000, 0.5, "M3", 0.08),
    Ingredient("garlic_sprout", "蒜苗", "kg", 1000, 0.5, "M3", 0.08),
    Ingredient("ginger", "生姜", "kg", 1000, 0.5, "M3", 0.05),
    Ingredient("garlic", "大蒜", "kg", 1000, 0.5, "M3", 0.05),
    Ingredient("scallion", "葱", "把", 500, 1, "M3", 0.05),
    Ingredient("cilantro", "香菜", "把", 250, 1, "M3", 0.08),
    Ingredient("cabbage", "酸菜/腌菜", "kg", 1000, 0.5, "M4", 0.05),
    Ingredient("preserved_mustard", "梅干菜", "袋", 500, 1, "M4", 0.0),
    Ingredient("peanut", "花生米", "kg", 1000, 0.5, "M4", 0.0),
    Ingredient("wood_ear", "木耳", "袋", 250, 1, "M4", 0.0),
    Ingredient("mushroom", "干香菇", "袋", 500, 1, "M4", 0.0),
    Ingredient("glutinous_rice", "糯米", "kg", 1000, 0.5, "M4", 0.0),
    Ingredient("glutinous_flour", "糯米粉", "袋", 500, 1, "M4", 0.0),
    Ingredient("red_date", "红枣", "袋", 500, 1, "M4", 0.0),
    Ingredient("bean_paste", "豆沙", "袋", 500, 1, "M4", 0.0),
    Ingredient("brown_sugar", "红糖", "袋", 500, 1, "M4", 0.0),
    Ingredient("white_sugar", "白糖", "袋", 500, 1, "M4", 0.0),
    Ingredient("tremella", "银耳", "袋", 500, 1, "M4", 0.0),
    Ingredient("starch", "淀粉", "袋", 500, 1, "M4", 0.0),
    Ingredient("cooking_oil", "菜籽油", "桶", 5000, 1, "M4", 0.0),
    Ingredient("broad_bean_paste", "郫县豆瓣", "袋", 500, 1, "M4", 0.0),
    Ingredient("chili_dried", "干辣椒", "袋", 500, 1, "M4", 0.0),
    Ingredient("pickled_chili", "泡椒", "袋", 500, 1, "M4", 0.0),
    Ingredient("pepper", "花椒", "袋", 250, 1, "M4", 0.0),
    Ingredient("soy_sauce", "酱油", "瓶", 500, 1, "M4", 0.0),
    Ingredient("vinegar", "香醋", "瓶", 500, 1, "M4", 0.0),
    Ingredient("cooking_wine", "料酒", "瓶", 500, 1, "M4", 0.0),
    Ingredient("salt", "食盐", "袋", 1000, 1, "M4", 0.0),
    Ingredient("msg", "鸡精", "袋", 500, 1, "M4", 0.0),
    Ingredient("sesame", "熟芝麻", "袋", 250, 1, "M4", 0.0),
]

# 菜品顺序号在同类里决定同类的默认上菜先后
DISHES: list[Dish] = [
    # ---------------- 凉菜 ----------------
    Dish("c01", "夫妻肺片", "cold", "cold", tags=("beef", "spicy", "peanut", "cilantro"),
         price_cents=3800,
         ingredients=(("beef", 200), ("peanut", 30), ("cooking_oil", 30), ("pepper", 10),
                      ("soy_sauce", 20), ("garlic", 10), ("cilantro", 10), ("sesame", 5))),
    Dish("c02", "红油口水鸡", "cold", "cold", tags=("chicken", "spicy", "peanut"),
         price_cents=4200,
         ingredients=(("chicken", 300), ("peanut", 20), ("cooking_oil", 40), ("pepper", 8),
                      ("soy_sauce", 20), ("vinegar", 15), ("garlic", 10), ("scallion", 10))),
    Dish("c03", "凉拌折耳根", "cold", "cold", tags=("vegetarian", "spicy"),
         price_cents=2200,
         ingredients=(("celtuce", 250), ("cooking_oil", 15), ("vinegar", 15),
                      ("chili_dried", 5), ("garlic", 8), ("salt", 5))),
    Dish("c04", "蒜泥白肉", "cold", "cold", tags=("pork", "spicy"),
         price_cents=3600,
         ingredients=(("pork_belly", 250), ("garlic", 20), ("cooking_oil", 25),
                      ("soy_sauce", 15), ("cucumber", 100))),
    Dish("c05", "红油耳丝", "cold", "cold", tags=("pork", "spicy", "offal"),
         price_cents=3200,
         ingredients=(("pork_ear", 200), ("cooking_oil", 25), ("chili_dried", 6),
                      ("scallion", 10), ("salt", 4))),
    Dish("c06", "凉拌黄瓜", "cold", "cold", tags=("vegetarian",),
         price_cents=1600,
         ingredients=(("cucumber", 300), ("garlic", 8), ("vinegar", 10), ("cooking_oil", 8))),
    Dish("c07", "卤水拼盘", "cold", "cold", tags=("beef", "pork", "offal"),
         price_cents=4800,
         ingredients=(("beef", 120), ("pork_ear", 100), ("pork_tripe", 80),
                      ("soy_sauce", 25), ("pepper", 5))),
    Dish("c08", "老醋花生", "cold", "cold", tags=("vegetarian", "peanut"),
         price_cents=1800,
         ingredients=(("peanut", 150), ("vinegar", 20), ("white_sugar", 10), ("salt", 3))),
    # ---------------- 热菜 ----------------
    Dish("h01", "香碗头菜", "hot", "steam", role="head", tags=("pork", "egg"),
         price_cents=5800,
         ingredients=(("pork_three", 300), ("egg", 100), ("starch", 30), ("mushroom", 20),
                      ("scallion", 10), ("ginger", 5))),
    Dish("h02", "一品肘子", "hot", "steam", role="head", tags=("pork",),
         price_cents=7800,
         ingredients=(("pork_elbow", 400), ("soy_sauce", 25), ("white_sugar", 15),
                      ("ginger", 10), ("starch", 20))),
    Dish("h03", "清蒸全鸡", "hot", "steam", role="head", tags=("chicken",),
         price_cents=8800,
         ingredients=(("chicken_whole", 800), ("ginger", 10), ("scallion", 10), ("salt", 5))),
    Dish("h04", "咸烧白", "hot", "steam", tags=("pork",),
         price_cents=5500,
         ingredients=(("pork_three", 300), ("cabbage", 60), ("soy_sauce", 15), ("white_sugar", 5))),
    Dish("h05", "粉蒸肉", "hot", "steam", tags=("pork",),
         price_cents=5200,
         ingredients=(("pork_belly", 300), ("glutinous_rice", 60), ("broad_bean_paste", 20),
                      ("ginger", 5))),
    Dish("h06", "粉蒸排骨", "hot", "steam", tags=("pork",),
         price_cents=5600,
         ingredients=(("pork_rib", 350), ("glutinous_rice", 60), ("broad_bean_paste", 20))),
    Dish("h07", "梅菜扣肉", "hot", "steam", tags=("pork",),
         price_cents=5800,
         ingredients=(("pork_belly", 350), ("preserved_mustard", 80), ("soy_sauce", 20),
                      ("white_sugar", 10))),
    Dish("h08", "四喜丸子", "hot", "steam", tags=("pork", "egg"), auspicious=True,
         price_cents=5600,
         ingredients=(("pork_belly", 300), ("egg", 50), ("starch", 30),
                      ("scallion", 10), ("ginger", 5))),
    Dish("h09", "豆瓣鱼", "hot", "simmer", tags=("fish", "spicy"), is_fish=True,
         price_cents=6800,
         ingredients=(("fish_carp", 700), ("broad_bean_paste", 50), ("ginger", 15),
                      ("garlic", 15), ("scallion", 15), ("cooking_oil", 60), ("vinegar", 10))),
    Dish("h10", "清蒸鲈鱼", "hot", "steam", tags=("fish",), is_fish=True,
         price_cents=7800,
         ingredients=(("fish_bass", 450), ("scallion", 15), ("ginger", 10),
                      ("soy_sauce", 20), ("cooking_oil", 25))),
    Dish("h11", "红烧鱼", "hot", "simmer", tags=("fish",), is_fish=True,
         price_cents=6600,
         ingredients=(("fish_carp", 700), ("soy_sauce", 30), ("white_sugar", 15),
                      ("ginger", 10), ("cooking_oil", 50))),
    Dish("h12", "鱼香肉丝", "hot", "fry", tags=("pork", "spicy"),
         price_cents=4200,
         ingredients=(("pork_belly", 250), ("wood_ear", 20), ("garlic_sprout", 60),
                      ("pickled_chili", 30), ("white_sugar", 10), ("vinegar", 15),
                      ("cooking_oil", 40))),
    Dish("h13", "回锅肉", "hot", "fry", tags=("pork", "spicy"),
         price_cents=4600,
         ingredients=(("pork_belly", 300), ("garlic_sprout", 80), ("broad_bean_paste", 30),
                      ("cooking_oil", 30), ("soy_sauce", 10))),
    Dish("h14", "蒜苗腊肉", "hot", "fry", tags=("pork",),
         price_cents=5200,
         ingredients=(("pork_cured", 250), ("garlic_sprout", 80), ("cooking_oil", 30))),
    Dish("h15", "宫保鸡丁", "hot", "fry", tags=("chicken", "spicy", "peanut"),
         price_cents=4800,
         ingredients=(("chicken", 250), ("peanut", 40), ("chili_dried", 10),
                      ("white_sugar", 15), ("vinegar", 10), ("cooking_oil", 40))),
    Dish("h16", "辣子鸡", "hot", "fry", tags=("chicken", "spicy"),
         price_cents=5800,
         ingredients=(("chicken", 350), ("chili_dried", 40), ("pepper", 10), ("cooking_oil", 60))),
    Dish("h17", "干煸四季豆", "hot", "fry", tags=("vegetarian", "spicy"),
         price_cents=2800,
         ingredients=(("green_bean", 350), ("chili_dried", 10), ("pepper", 8),
                      ("cooking_oil", 50), ("salt", 5))),
    Dish("h18", "麻婆豆腐", "hot", "fry", tags=("spicy", "beef"),
         price_cents=2600,
         ingredients=(("tofu", 400), ("beef", 50), ("broad_bean_paste", 30),
                      ("pepper", 8), ("cooking_oil", 40))),
    Dish("h19", "水煮肉片", "hot", "simmer", tags=("pork", "spicy"),
         price_cents=5200,
         ingredients=(("pork_belly", 350), ("cabbage", 100), ("chili_dried", 25),
                      ("pepper", 8), ("cooking_oil", 60))),
    Dish("h20", "毛血旺", "hot", "simmer", tags=("pork", "spicy", "offal"),
         price_cents=5800,
         ingredients=(("duck_blood", 300), ("pork_tripe", 80), ("cabbage", 100),
                      ("chili_dried", 30), ("pepper", 10), ("cooking_oil", 60))),
    Dish("h21", "白油肚条", "hot", "fry", tags=("pork", "offal"),
         price_cents=4800,
         ingredients=(("pork_tripe", 300), ("cucumber", 80), ("starch", 20), ("cooking_oil", 30))),
    # ---------------- 汤菜 ----------------
    Dish("s01", "酥肉汤", "soup", "simmer", tags=("pork", "egg"),
         price_cents=3800,
         ingredients=(("pork_belly", 200), ("egg", 60), ("starch", 50),
                      ("cabbage", 60), ("scallion", 10))),
    Dish("s02", "三鲜汤", "soup", "simmer", tags=("seafood", "egg"),
         price_cents=4200,
         ingredients=(("shrimp", 100), ("egg", 40), ("wood_ear", 10),
                      ("cucumber", 60), ("scallion", 10))),
    Dish("s03", "冬瓜排骨汤", "soup", "simmer", tags=("pork",),
         price_cents=4000,
         ingredients=(("pork_rib", 250), ("winter_melon", 200), ("ginger", 5), ("scallion", 10))),
    Dish("s04", "全家福汤", "soup", "simmer", tags=("seafood", "pork", "egg"), auspicious=True,
         price_cents=5800,
         ingredients=(("shrimp", 80), ("pork_belly", 100), ("egg", 30),
                      ("mushroom", 20), ("cabbage", 60))),
    Dish("s05", "酸菜鱼汤", "soup", "simmer", tags=("fish", "spicy"), is_fish=True,
         price_cents=4500,
         ingredients=(("fish_carp", 500), ("cabbage", 150), ("pickled_chili", 30),
                      ("ginger", 10), ("cooking_oil", 30))),
    # ---------------- 甜品 ----------------
    Dish("d01", "八宝饭", "dessert", "steam", tags=("vegetarian", "sweet"), auspicious=True,
         price_cents=2600,
         ingredients=(("glutinous_rice", 200), ("bean_paste", 80), ("red_date", 50),
                      ("white_sugar", 30), ("cooking_oil", 20))),
    Dish("d02", "甜烧白", "dessert", "steam", role="finale", tags=("pork", "sweet"),
         auspicious=True, price_cents=4800,
         ingredients=(("pork_three", 250), ("bean_paste", 80),
                      ("glutinous_rice", 80), ("white_sugar", 30))),
    Dish("d03", "红糖糍粑", "dessert", "fry", tags=("vegetarian", "sweet"),
         price_cents=2200,
         ingredients=(("glutinous_flour", 150), ("brown_sugar", 40), ("cooking_oil", 40))),
    Dish("d04", "冰糖银耳羹", "dessert", "simmer", role="finale", tags=("vegetarian", "sweet"),
         price_cents=2200,
         ingredients=(("tremella", 40), ("red_date", 30), ("white_sugar", 30))),
    Dish("d05", "醪糟汤圆", "dessert", "simmer", role="finale", tags=("vegetarian", "sweet", "egg"),
         auspicious=True, price_cents=2000,
         ingredients=(("glutinous_flour", 100), ("white_sugar", 30),
                      ("cooking_wine", 20), ("egg", 20))),
    Dish("d06", "时令果盘", "dessert", "cold", tags=("vegetarian",),
         price_cents=3000, ingredients=(("winter_melon", 300), ("white_sugar", 10))),
]

# 同类里按列表顺序编号，用于同类的默认上菜次序
for _i, _d in enumerate(DISHES):
    object.__setattr__(_d, "sort", _i)

PRESETS = [
    {
        "id": "wedding18",
        "name": "喜宴 · 十八道（标准）",
        "kind": "wedding",
        "note": "四凉十热三汤一甜（共十八道）；头菜香碗，鱼倒数第二，甜烧白压轴",
        "dish_ids": ["c01", "c02", "c04", "c06", "h01", "h06", "h07", "h13", "h12",
                     "h15", "h16", "h17", "h19", "h08", "s01", "s03", "s05", "d02"],
    },
    {
        "id": "wedding12",
        "name": "喜宴 · 十二道（小场）",
        "kind": "wedding",
        "note": "三凉六热两汤一甜；适合三十桌以内",
        "dish_ids": ["c01", "c03", "c06", "h01", "h05", "h12", "h17", "h08",
                     "s01", "s03", "s05", "d02"],
    },
    {
        "id": "funeral15",
        "name": "白事 · 十五道（标准）",
        "kind": "funeral",
        "note": "三凉八热三汤一甜；不上寓意喜庆的菜，银耳羹压轴",
        "dish_ids": ["c01", "c03", "c05", "h01", "h05", "h07", "h12", "h17",
                     "h14", "h21", "h11", "s01", "s03", "s05", "d04"],
    },
    {
        "id": "funeral9",
        "name": "白事 · 九道（小场）",
        "kind": "funeral",
        "note": "两凉四热两汤一甜；素净为主，银耳羹压轴",
        "dish_ids": ["c03", "c06", "h01", "h05", "h17", "h11", "s03", "s05", "d04"],
    },
]

CATEGORIES = {
    "cold": "凉菜",
    "hot": "热菜",
    "soup": "汤菜",
    "dessert": "甜品",
}

RESTRICTION_OPTIONS = [
    {"key": "spicy", "label": "忌辣", "tags": ["spicy"]},
    {"key": "beef", "label": "忌牛羊肉", "tags": ["beef"]},
    {"key": "pork", "label": "忌猪肉", "tags": ["pork"]},
    {"key": "chicken", "label": "忌鸡肉", "tags": ["chicken"]},
    {"key": "fish", "label": "忌鱼虾", "tags": ["fish", "seafood"]},
    {"key": "peanut", "label": "忌花生", "tags": ["peanut"]},
    {"key": "egg", "label": "忌鸡蛋", "tags": ["egg"]},
    {"key": "cilantro", "label": "忌香菜", "tags": ["cilantro"]},
]

# 班子灶具
STOVE_INVENTORY = 6          # 同时能支起的灶口总数
STEAM_PER_STOVE = 2          # 一口灶同时能蒸的菜品数量
FRY_PER_STOVE = 3            # 一口灶同时能炒的菜品数量
RESERVE_TABLES = 3           # 备料单自带几桌余量

DISH_BY_ID = {d.id: d for d in DISHES}
INGREDIENT_BY_ID = {i.id: i for i in INGREDIENTS}
MARKET_BY_ID = {m["id"]: m for m in MARKETS}
RESTRICTION_BY_KEY = {r["key"]: r for r in RESTRICTION_OPTIONS}

# 各市场行情价（每采购单位，分）。只用于估算，正式下单按当天市价。
PRICE_CENTS = {
    "pork_belly": 2800, "pork_three": 3000, "pork_rib": 3600, "pork_elbow": 3200,
    "pork_ear": 3000, "pork_tripe": 4000, "pork_cured": 4600, "beef": 5600,
    "duck_blood": 1200, "chicken_whole": 3600, "chicken": 2600, "fish_bass": 2200,
    "fish_carp": 3000, "shrimp": 5600, "tofu": 600, "egg": 2400, "green_bean": 900,
    "cucumber": 500, "celtuce": 1200, "winter_melon": 400, "garlic_sprout": 1600,
    "ginger": 1400, "garlic": 1000, "scallion": 500, "cilantro": 500, "cabbage": 800,
    "preserved_mustard": 900, "peanut": 1600, "wood_ear": 700, "mushroom": 1800,
    "glutinous_rice": 700, "glutinous_flour": 600, "red_date": 800, "bean_paste": 900,
    "brown_sugar": 500, "white_sugar": 450, "tremella": 1000, "starch": 400,
    "cooking_oil": 11000, "broad_bean_paste": 900, "chili_dried": 1500, "pickled_chili": 1200,
    "pepper": 2200, "soy_sauce": 700, "vinegar": 600, "cooking_wine": 500,
    "salt": 300, "msg": 1200, "sesame": 900,
}
