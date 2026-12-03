# 坝坝宴 · 接单与出菜

川渝农村流动厨师班子的接单系统。一个厨师长带十几个帮工，一场几十上百桌：主家用手机网页选日子、桌数和菜单；厨师长端按菜单和桌数生成备料单，再分到四个菜市场的采购单；开席那天帮工端看每一桌上到第几道，厨师长和主家端看全场出菜进度。哪一端点了上菜，其余两端通过 WebSocket 马上看到。

## 跑起来

需要 Python 3.11+ 和 Node 18+。

```powershell
# 后端
cd backend
pip install -r requirements.txt

# 前端（开发时）
cd frontend
npm install
npm run dev            # http://localhost:5173 ，/api 和 /ws 代理到 8000
```

另开一个终端起后端：

```powershell
cd backend
python -m uvicorn app.main:app --reload --port 8000
```

不想分两个服务：先 `npm run build`，前端产物在 `frontend/dist`，后端启动时会自动把 `/` 挂成这个静态站点，直接开 http://127.0.0.1:8000 就能用。数据库是 `backend/banquet.db`（SQLite，WAL），可用 `BANQUET_DB` 环境变量换路径。

四个页面（同一套前端，不同入口）：

| 页面 | 地址 | 谁用 |
| --- | --- | --- |
| 主家点菜 | `/#/order` | 主家：选日子、桌数、菜单，标忌口桌 |
| 厨师长备料 | `/#/chef` | 厨师长：备料单、分市场采购单、临时加桌 |
| 开席出菜 | `/#/serve` | 帮工：每桌点「上菜」 |
| 全场进度 | `/#/progress` | 厨师长、主家：全场出菜进度 |

## 规矩是怎么落到代码里的

**喜宴菜数成双**：下单时校验菜数必须偶数，最少八道（`domain.validate_menu`）。白事不限单双，但不许上 `auspicious=True` 的菜（八宝饭、四喜丸子、全家福汤、醪糟汤圆、甜烧白）。

**头菜和压轴**：每道菜带 `role`，`head` 固定排热菜第一道，`finale` 固定排最末。每场只能各有一道，缺了或重了都不让下单。

**鱼倒数第二**：菜单里必须有鱼（`is_fish`），排上菜顺序时统一挪到倒数第二个位置，压轴仍在最末。鱼本身不算喜庆菜，白事照常可以上。

**上菜顺序**：凉菜 → 热菜 → 汤菜 → 甜品四组；组内按目录顺序；头菜、压轴、鱼的位置再按上面的规矩钉死（`domain.build_serve_order`）。

**忌口桌换菜**：主家或厨师长按桌号打勾（忌辣、忌牛羊、忌猪、忌鸡、忌鱼虾、忌花生、忌蛋、忌香菜）。每桌单独算：碰忌口的菜换成同类里不犯忌口的、不跟本桌其它菜重样的菜（`choose_substitute`）。头菜、压轴只能换同样角色的，因为位置是规矩钉死的。同类换不出时才跨类补位（热菜先补汤菜，不拿甜品顶上），并给出提示。同一种忌口的两桌换同样的菜，厨房少做一道新菜。备料和采购按"实际每桌的菜"统计，不是按标准菜单。

**灶口**：蒸菜每口灶同时管 2 道、炒菜管 3 道，`所需灶口 = ⌈蒸菜/2⌉ + ⌈炒菜/3⌉`（至少 1 口）。班子共 6 口灶，同一日各场灶口加起来超 6 口就不让接（`domain.availability_message`）。天数用 `GET /api/schedule/{date}` 查当天已排几口、还剩几口。

**备料与余量**：备料单按"本场桌数 + 3 桌余量"备料，余量写进快照。临时加桌时先扣余量，扣完不够的才进补采购单（`domain.restock_plan`）。补采购单同样按市场分组、按包装单位取整。

**采购**：49 种原料，按下单步长向上取整（kg 按 0.5、整鸡按只、鸡蛋按板 30 枚、油按桶 5kg、葱按把……），带 0~8% 的择洗损耗，按四个市场分组并估算金额（单价是示例行情，正式按当天市价）。

**上菜进度**：`serving.marked` 事件带该桌最新状态和全场统计一起推。每桌的「上到第几道」按连续进度算（中间漏上的也计入已上数）；接口只收本桌菜单里有的菜（忌口桌按换菜后的菜单上）。帮工端主按钮是"下一道"，自动取该桌顺序里第一道没上的。

## 数据

- `backend/app/catalog.py`：40 道菜（凉 8 / 热 22 / 汤 5 / 甜 6）、49 种原料、4 个市场、单价、蒸炒属性、每桌克数、4 套现成菜单（喜宴十八/十二道、白事十五/九道）。
- `backend/app/domain.py`：全部规矩。
- `backend/app/services.py`：接单、改单、加桌、上菜、WebSocket 广播（`Broker`）。
- `backend/app/main.py`：路由与静态站点挂载。

配方是自己编的估算标准（每桌 10 人），厨师长接手时按当地行情和主家口味复核。

## 测试

```powershell
cd backend
pip install pytest httpx
python -m pytest tests -q
```

26 个后端测试：菜单规矩、灶口、换菜不重样、采购取整与分市场、加桌先用余量、上菜顺序与撤销、同日灶口超限、WebSocket 推送到第二条连接。

浏览器端到端（需要 `pip install playwright && playwright install chromium`，以及 `npx vite build` 出的静态站点）：

```powershell
BANQUET_DB=/tmp/e2e.db python -m uvicorn app.main:app --app-dir backend --port 8001
$env:E2E_BASE="http://127.0.0.1:8001"; python -I scripts/e2e_ui.py
```

走一遍主家下单 → 厨师长标忌口/加桌 → 帮工上菜 → 进度页靠推送自己更新。

## 接口

```
GET    /api/catalog
POST   /api/menus/check                  {kind, dish_ids} → 错误、提醒、排好的上菜顺序
GET    /api/banquets?date=YYYY-MM-DD
POST   /api/banquets                     接单（可带 tables_detail 忌口）
GET    /api/banquets/{id}                全量状态（菜单、备料、每桌进度）
PATCH  /api/banquets/{id}/prep           改桌数/忌口/备注，重算备料和采购
POST   /api/banquets/{id}/extra-tables   临时加桌 → 先用余量再补采购
POST   /api/banquets/{id}/status         placed/cooking/serving/done/cancelled
POST   /api/banquets/{id}/serve          指定桌、指定菜上菜
POST   /api/banquets/{id}/advance        「下一道」
DELETE /api/banquets/{id}/serve/{table}/{dish}
GET    /api/schedule/{date}              当天灶口占用
WS     /ws/banquets/{id}                 snapshot → serving.marked / tables.added / …
```
