"""라이브 페이지 화면 갈무리 — 보고용 (아이폰·데스크톱)

    python3 _tests/live_shots.py
"""
import pathlib
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
SHOTS = ROOT / "screenshots"
SHOTS.mkdir(exist_ok=True)
URL = "https://mujusang.github.io/sk-tennis/"

with sync_playwright() as p:
    b = p.chromium.launch()
    errors = []
    for name, w, h, mobile in [("live_아이폰_390", 390, 844, True), ("live_데스크톱_430", 430, 950, False)]:
        ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=2,
                            is_mobile=mobile, has_touch=mobile)
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.goto(URL, wait_until="networkidle")
        pg.wait_for_selector(".hero-title", timeout=20000)
        pg.wait_for_timeout(600)
        pg.screenshot(path=str(SHOTS / (name + "_오늘.png")), full_page=True)
        pg.screenshot(path=str(SHOTS / (name + "_첫화면.png")))
        print(name, "badge:", pg.inner_text("#modeBadge"), "| title:", pg.inner_text(".hero-title"))
        ctx.close()
    ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    pg.goto(URL, wait_until="networkidle")
    pg.wait_for_selector(".hero-title")
    pg.click('[data-act="tab"][data-tab="people"]')
    pg.wait_for_timeout(800)
    pg.screenshot(path=str(SHOTS / "live_아이폰_390_개인.png"), full_page=True)
    pg.click('[data-act="tab"][data-tab="roster"]')
    pg.wait_for_timeout(600)
    pg.screenshot(path=str(SHOTS / "live_아이폰_390_회원.png"), full_page=True)
    b.close()
print("pageerror:", errors)
