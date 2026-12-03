"""FastAPI 路由。"""
from __future__ import annotations

import asyncio
from pathlib import Path
from contextlib import asynccontextmanager
from typing import Any

from fastapi import APIRouter, FastAPI, Path as FPath, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import catalog, db, domain, services


class BanquetCreate(BaseModel):
    host_name: str = Field(min_length=1, max_length=40)
    kind: str = Field(pattern="^(wedding|funeral)$")
    event_date: str
    address: str = Field(default="", max_length=200)
    tables: int = Field(ge=1, le=200)
    dish_ids: list[str] = Field(min_length=1)
    tables_detail: list["TableRestriction"] = Field(default_factory=list)


class TableRestriction(BaseModel):
    """tables_detail 的单项：某桌标了哪些忌口。"""
    table_no: int
    restrictions: list[str] = Field(default_factory=list)


class PrepUpdate(BaseModel):
    tables: int | None = Field(default=None, ge=1, le=200)
    tables_detail: list[TableRestriction] = Field(default_factory=list)
    head_chef_note: str | None = None


class ExtraTables(BaseModel):
    tables: int = Field(ge=1, le=100)


class ServeAction(BaseModel):
    table_no: int
    dish_id: str | None = None
    served_by: str = Field(default="", max_length=40)


class AdvanceAction(BaseModel):
    table_no: int
    served_by: str = Field(default="", max_length=40)


class StatusUpdate(BaseModel):
    status: str


api = APIRouter(prefix="/api")


@api.get("/catalog")
def get_catalog():
    return {
        "markets": catalog.MARKETS,
        "categories": catalog.CATEGORIES,
        "restrictions": catalog.RESTRICTION_OPTIONS,
        "presets": catalog.PRESETS,
        "stove_inventory": catalog.STOVE_INVENTORY,
        "reserve_tables": catalog.RESERVE_TABLES,
        "dishes": [
            {
                "id": d.id,
                "name": d.name,
                "category": d.category,
                "category_label": catalog.CATEGORIES[d.category],
                "cooking": d.cooking,
                "role": d.role,
                "auspicious": d.auspicious,
                "is_fish": d.is_fish,
                "tags": list(d.tags),
                "price_cents": d.price_cents,
            }
            for d in catalog.DISHES
        ],
        "market_prices": [
            {"ingredient_id": i.id, "name": i.name, "unit": i.purchase_unit,
             "unit_price_cents": catalog.PRICE_CENTS.get(i.id, 0)}
            for i in catalog.INGREDIENTS
        ],
    }


@api.post("/menus/check")
def check_menu(payload: dict[str, Any]):
    kind = payload.get("kind", "")
    ids = payload.get("dish_ids") or []
    if not isinstance(ids, list):
        raise domain.DomainError(["dish_ids 要是数组"])
    errors = domain.validate_menu(kind, ids)
    order = domain.build_serve_order([d for d in ids if d in catalog.DISH_BY_ID])
    counts = domain.base_dish_counts(ids) if not errors else {
        c: sum(1 for d in ids if d in catalog.DISH_BY_ID and catalog.DISH_BY_ID[d].category == c)
        for c in domain.CAT_ORDER
    }
    return {
        "ok": not errors,
        "errors": errors,
        "warnings": domain.menu_warnings(kind, [d for d in ids if d in catalog.DISH_BY_ID]),
        "dish_count": len(ids),
        "counts": counts,
        "stoves": domain.stove_requirement([d for d in ids if d in catalog.DISH_BY_ID]),
        "serve_order": [
            {
                "index": i + 1,
                "dish_id": d,
                "name": catalog.DISH_BY_ID[d].name,
                "category_label": catalog.CATEGORIES[catalog.DISH_BY_ID[d].category],
                "role": catalog.DISH_BY_ID[d].role,
                "is_fish": catalog.DISH_BY_ID[d].is_fish,
            }
            for i, d in enumerate(order)
        ],
    }


@api.get("/banquets")
def get_banquets(date: str | None = Query(default=None)):
    with db.connect() as conn:
        return services.list_banquets(conn, domain.parse_iso_date(date) if date else None)


@api.post("/banquets")
def post_banquet(payload: BanquetCreate):
    with db.connect() as conn:
        return services.create_banquet(conn, payload.model_dump())


@api.get("/banquets/{banquet_id}")
def get_banquet(banquet_id: int = FPath(ge=1)):
    with db.connect() as conn:
        return services.banquet_detail(conn, banquet_id)


@api.patch("/banquets/{banquet_id}/prep")
def patch_prep(banquet_id: int, payload: PrepUpdate):
    with db.connect() as conn:
        return services.update_banquet(conn, banquet_id, payload.model_dump(exclude_none=True))


@api.post("/banquets/{banquet_id}/extra-tables")
def post_extra_tables(banquet_id: int, payload: ExtraTables):
    with db.connect() as conn:
        return services.add_extra_tables(conn, banquet_id, payload.model_dump())


@api.post("/banquets/{banquet_id}/status")
def post_status(banquet_id: int, payload: StatusUpdate):
    with db.connect() as conn:
        return services.update_status(conn, banquet_id, payload.status)


@api.post("/banquets/{banquet_id}/serve")
def post_serve(banquet_id: int, payload: ServeAction):
    with db.connect() as conn:
        return services.mark_served(conn, banquet_id, payload.model_dump())


@api.post("/banquets/{banquet_id}/advance")
def post_advance(banquet_id: int, payload: AdvanceAction):
    with db.connect() as conn:
        return services.advance_table(conn, banquet_id, payload.model_dump())


@api.delete("/banquets/{banquet_id}/serve/{table_no}/{dish_id}")
def delete_serve(banquet_id: int, table_no: int, dish_id: str):
    with db.connect() as conn:
        return services.unmark_served(conn, banquet_id, table_no, dish_id)


@api.get("/schedule/{event_date}")
def get_schedule(event_date: str):
    with db.connect() as conn:
        return services.day_schedule(conn, domain.parse_iso_date(event_date))


@api.get("/health")
def health():
    return {"ok": True}


def create_app() -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        db.init_db()
        services.bind_loop(asyncio.get_running_loop())
        yield

    app = FastAPI(title="坝坝宴接单与出菜系统", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(api)

    @app.exception_handler(domain.DomainError)
    async def domain_error_handler(request, exc: domain.DomainError):
        from fastapi.responses import JSONResponse
        return JSONResponse(status_code=exc.status_code, content={"errors": exc.messages})

    @app.websocket("/ws/banquets/{banquet_id}")
    async def ws_banquet(ws: WebSocket, banquet_id: int):
        await ws.accept()
        q = await services.broker.join(banquet_id)
        try:
            with db.connect() as conn:
                detail = services.banquet_detail(conn, banquet_id)
            await ws.send_json({"type": "snapshot", "banquet_id": banquet_id,
                                "at": services.now_iso(), "data": detail})
            while True:
                event = await q.get()
                await ws.send_json(event)
        except WebSocketDisconnect:
            pass
        except Exception:
            pass
        finally:
            await services.broker.leave(banquet_id, q)

    dist = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
    if (dist / "index.html").exists():
        app.mount("/", StaticFiles(directory=str(dist), html=True), name="ui")

    return app


app = create_app()
