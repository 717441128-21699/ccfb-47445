"""端到端走一遍：主家下单 → 厨师长备料/加桌 → 帮工出菜 → 另两端收到推送。

用法（先起后端，可指定独立库避免污染开发数据）：
    BANQUET_DB=/tmp/e2e.db py -m uvicorn app.main:app --app-dir backend --port 8001
    E2E_BASE=http://127.0.0.1:8001 py -I scripts/e2e_ui.py
"""
from __future__ import annotations

import json
import os
import sys

from playwright.sync_api import sync_playwright

BASE = os.environ.get("E2E_BASE", "http://127.0.0.1:8000")
os.makedirs("shots", exist_ok=True)
errors: list[str] = []


def check(page, name: str) -> None:
    page.screenshot(path=f"shots/{name}.png", full_page=True)


with sync_playwright() as p:
    browser = p.chromium.launch()
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})

    def page(name: str):
        pg = ctx.new_page()
        pg.on("pageerror", lambda e, n=name: errors.append(f"[{n}] {e}"))
        pg.on(
            "console",
            lambda m, n=name: errors.append(f"[{n}:{m.type}] {m.text}") if m.type == "error" else None,
        )
        return pg

    # ---- 主家点菜
    host = page("host")
    host.goto(BASE + "/#/order")
    host.wait_for_selector("text=先把日子、桌数定了")
    host.fill("input[placeholder*='李渡镇张德贵']", "张德贵")
    host.fill("input[placeholder*='双河村三组院坝']", "双河村三组")
    host.fill("input[type=date]", "2026-12-18")
    host.click("text=喜宴 · 十八道（标准）")
    host.wait_for_timeout(700)
    assert "可以下单" in host.inner_text("body")
    check(host, "order")
    host.click("button.btn.primary.big")
    host.wait_for_selector("text=接单成功", timeout=15000)
    check(host, "order-done")

    # ---- 厨师长备料
    chef = page("chef")
    chef.goto(BASE + "/#/chef")
    chef.wait_for_selector("text=城北农贸市场", timeout=15000)
    assert "城北农贸市场" in chef.inner_text("body")
    check(chef, "chef")
    # 5 号桌忌辣
    chef.locator("table.data tbody tr").nth(4).locator("input[type=checkbox]").nth(0).check()
    chef.click("text=重算备料单和采购单")
    chef.wait_for_timeout(900)
    check(chef, "chef-restricted")
    # 临时加 2 桌
    chef.fill("input[type=number] >> nth=-1", "2")
    chef.click("text=加桌并算补采购")
    chef.wait_for_timeout(900)
    assert "备料余量够" in chef.inner_text("body") or "余量不够" in chef.inner_text("body")
    check(chef, "chef-extra")

    # ---- 帮工出菜
    serve = page("serve")
    serve.goto(BASE + "/#/serve")
    serve.wait_for_selector("text=帮工端", timeout=15000)
    serve.fill("input[placeholder*='王小妹']", "王小妹")
    serve.wait_for_timeout(800)
    assert "1 号桌" in serve.inner_text("body")
    check(serve, "serve")

    # ---- 进度端另开一页，先记下状态
    prog = page("progress")
    prog.goto(BASE + "/#/progress")
    prog.wait_for_selector("text=全场已上", timeout=15000)
    prog.wait_for_timeout(1200)
    before = prog.inner_text("body")

    # 帮工给 1 号桌连上三道
    for _ in range(3):
        serve.locator(".grid > section").nth(0).locator("button.btn.big").click()
        serve.wait_for_timeout(300)
    serve.wait_for_timeout(900)
    assert "3/18" in serve.inner_text("body")
    after = prog.inner_text("body")
    pushed = before != after
    check(prog, "progress")
    browser.close()

print("进度页收到推送：", pushed)
print("页面报错：", json.dumps(errors, ensure_ascii=False))
sys.exit(0 if pushed and not errors else 1)
