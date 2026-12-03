"""SQLite 存取。单文件库，WAL 模式，够一个班子用。"""
from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

DB_PATH = Path(os.environ.get("BANQUET_DB", Path(__file__).resolve().parent.parent / "banquet.db"))

SCHEMA = """
CREATE TABLE IF NOT EXISTS banquets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL UNIQUE,
    host_name TEXT NOT NULL,
    kind TEXT NOT NULL,
    event_date TEXT NOT NULL,
    address TEXT NOT NULL,
    tables INTEGER NOT NULL,
    extra_tables INTEGER NOT NULL DEFAULT 0,
    base_tables INTEGER NOT NULL,
    dish_ids TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'placed',
    head_chef_note TEXT NOT NULL DEFAULT '',
    prep_snapshot TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS table_overrides (
    banquet_id INTEGER NOT NULL,
    table_no INTEGER NOT NULL,
    restriction_keys TEXT NOT NULL,
    menu TEXT NOT NULL,
    PRIMARY KEY (banquet_id, table_no),
    FOREIGN KEY (banquet_id) REFERENCES banquets(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS servings (
    banquet_id INTEGER NOT NULL,
    table_no INTEGER NOT NULL,
    dish_id TEXT NOT NULL,
    served_at TEXT NOT NULL,
    served_by TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (banquet_id, table_no, dish_id),
    FOREIGN KEY (banquet_id) REFERENCES banquets(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS extra_orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    banquet_id INTEGER NOT NULL,
    tables INTEGER NOT NULL,
    purchase_snapshot TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (banquet_id) REFERENCES banquets(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_banquet_date ON banquets(event_date);
"""


def init_db(path: Path | None = None) -> None:
    p = path or DB_PATH
    p.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(p) as conn:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.executescript(SCHEMA)


@contextmanager
def connect(path: Path | None = None) -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(path or DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def row_to_dict(row: sqlite3.Row | None) -> dict | None:
    return dict(row) if row is not None else None


def json_list(value: str | None) -> list:
    if not value:
        return []
    try:
        data = json.loads(value)
    except json.JSONDecodeError:
        return []
    return data if isinstance(data, list) else []
