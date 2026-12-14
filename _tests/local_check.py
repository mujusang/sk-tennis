"""부곡 SK 테니스 웹앱 — 로컬 화면 점검 (실서버 호출)

    python3 _tests/local_check.py

· http://127.0.0.1:8755/ (python -m http.server) 를 열어
· 첫 화면·기록·개인·회원 탭을 돌고, 콘솔 오류를 모은다
· 데스크톱(430·760) 과 아이폰(390) 화면을 찍는다
"""
import json
import pathlib
import sys
import threading
import http.server
import socketserver

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
PORT = 8755
SHOTS = ROOT / "screenshots"
SHOTS.mkdir(exist_ok=True)


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(ROOT), **kw)

    def log_message(self, *a):
        pass


def serve():
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.TCPServer(("127.0.0.1", PORT), Handler) as httpd:
        httpd.serve_forever()


def main():
    t = threading.Thread(target=serve, daemon=True)
    t.start()

    errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 430, "height": 950}, device_scale_factor=2)
        page = ctx.new_page()
        page.on("console", lambda m: errors.append("console:" + m.type + ":" + m.text) if m.type in ("error",) else None)
        page.on("pageerror", lambda e: errors.append("pageerror:" + str(e)))
        page.goto("http://127.0.0.1:%d/" % PORT, wait_until="networkidle")
        page.wait_for_selector(".hero-title", timeout=15000)
        title = page.inner_text(".hero-title")
        stats = page.inner_text(".hero-stats").replace("\n", " ")
        badge = page.inner_text("#modeBadge")
        print("첫 화면:", title, "|", stats, "|", badge)
        page.screenshot(path=str(SHOTS / "01_today_desktop.png"), full_page=True)

        # 기록
        page.click('[data-act="tab"][data-tab="history"]')
        page.wait_for_timeout(400)
        page.screenshot(path=str(SHOTS / "02_history.png"), full_page=True)
        # 개인
        page.click('[data-act="tab"][data-tab="people"]')
        page.wait_for_timeout(400)
        people = page.inner_text("#app")
        print("개인 탭 첫 줄:", people.split("\n")[0:4])
        page.screenshot(path=str(SHOTS / "03_people.png"), full_page=True)
        # 회원
        page.click('[data-act="tab"][data-tab="roster"]')
        page.wait_for_timeout(400)
        page.screenshot(path=str(SHOTS / "04_roster.png"), full_page=True)

        # 열람 모드 잠금 — 점수 입력 시도
        page.click('[data-act="tab"][data-tab="today"]')
        page.wait_for_timeout(300)
        page.click('[data-act="attend"]')
        page.wait_for_timeout(400)
        pin_open = page.is_visible("#pinInput")
        print("출석 누르면 PIN 창:", pin_open)
        page.screenshot(path=str(SHOTS / "05_pin_sheet.png"))

        # 틀린 PIN
        page.fill("#pinInput", "1234")
        page.click('[data-act="pinGo"]')
        page.wait_for_timeout(1200)
        print("틀린 PIN 안내:", page.inner_text("#pinErr"))

        # 맞는 PIN
        page.fill("#pinInput", "2027")
        page.click('[data-act="pinGo"]')
        page.wait_for_timeout(2000)
        print("로그인 뒤 배지:", page.inner_text("#modeBadge"))
        page.screenshot(path=str(SHOTS / "06_admin_today.png"), full_page=True)

        # 아이폰 화면
        ctx2 = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=3, is_mobile=True, has_touch=True)
        m = ctx2.new_page()
        m.on("pageerror", lambda e: errors.append("mobile-pageerror:" + str(e)))
        m.goto("http://127.0.0.1:%d/" % PORT, wait_until="networkidle")
        m.wait_for_selector(".hero-title", timeout=15000)
        m.screenshot(path=str(SHOTS / "07_today_iphone.png"), full_page=True)
        m.click('[data-act="tab"][data-tab="people"]')
        m.wait_for_timeout(400)
        m.screenshot(path=str(SHOTS / "08_people_iphone.png"), full_page=True)
        browser.close()

    print("\n콘솔 오류:", len(errors))
    for e in errors[:10]:
        print("  -", e)
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
