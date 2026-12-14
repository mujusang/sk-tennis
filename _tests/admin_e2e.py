"""부곡 SK 테니스 웹앱 — 회장단 흐름 실제 서버 왕복 검증

    python3 _tests/admin_e2e.py

열람 → PIN → 새 회차 → 조 배정 → 대진 → 점수 → 순위 → 회차 삭제(원복)
까지 화면에서 실제로 눌러 서버에 저장되는지 확인하고, 테스트 흔적을 지운다.
"""
import pathlib
import re
import sys
import threading
import http.server
import socketserver

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
PORT = 8757
SHOTS = ROOT / "screenshots"
SHOTS.mkdir(exist_ok=True)
TITLE = "[테스트] 자동 검증"

passed = 0
failed = 0


def check(name, cond, extra=""):
    global passed, failed
    if cond:
        passed += 1
        print("  ✓", name)
    else:
        failed += 1
        print("  ✗", name, extra)


class H(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(ROOT), **kw)

    def log_message(self, *a):
        pass


def main():
    socketserver.TCPServer.allow_reuse_address = True
    srv = socketserver.TCPServer(("127.0.0.1", PORT), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    errors = []

    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 430, "height": 950}, device_scale_factor=2)
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.goto(f"http://127.0.0.1:{PORT}/", wait_until="networkidle")
        pg.wait_for_selector(".hero-title")

        print("\n[1] 열람 모드")
        check("열람 배지", "열람" in pg.inner_text("#modeBadge"))
        check("12월 회차 먼저", "12월 월례회" in pg.inner_text(".hero-title"))
        pg.click('[data-act="match"]') if pg.locator('[data-act="match"]').count() else pg.click('[data-act="gen"]')
        pg.wait_for_timeout(500)
        check("열람 중 PIN 창", pg.is_visible("#pinInput"))
        pg.click('[data-act="mclose"]')

        print("\n[2] 회장단 로그인")
        pg.click("#authBtn")
        pg.wait_for_timeout(300)
        pg.fill("#pinInput", "2027")
        pg.click('[data-act="pinGo"]')
        pg.wait_for_timeout(1800)
        check("편집 배지", "편집" in pg.inner_text("#modeBadge"))

        print("\n[3] 새 회차")
        pg.click('.row [data-act="new"]')
        pg.wait_for_timeout(400)
        pg.fill("#fTitle", TITLE)
        pg.fill("#fDate", "2026-12-14")
        pg.click('[data-act="nmode"][data-m="kdk_ab"]')
        pg.wait_for_timeout(200)
        pg.click('[data-act="createSession"]')
        pg.wait_for_timeout(2500)
        check("새 회차 열림", TITLE in pg.inner_text(".hero-title"), pg.inner_text(".hero-title"))
        check("참석 11명", "11" in pg.inner_text(".hero-stats"))
        body = pg.inner_text("#app")
        check("A조·B조 배정됨", "A조" in body and "B조" in body)
        pg.screenshot(path=str(SHOTS / "10_new_session.png"), full_page=True)

        print("\n[4] 대진 짜기")
        pg.click('[data-act="gen"]')
        pg.wait_for_timeout(500)
        pg.screenshot(path=str(SHOTS / "11_gen_modal.png"))
        pg.click('[data-act="doGenerate"]')
        pg.wait_for_timeout(2500)
        cards = pg.locator('[data-act="match"]').count()
        check("대진 카드 생성", cards > 0, cards)
        pg.screenshot(path=str(SHOTS / "12_bracket.png"), full_page=True)

        print("\n[5] 점수 입력")
        pg.locator('[data-act="match"]').first.click()
        pg.wait_for_timeout(500)
        check("점수판 열림", pg.is_visible(".pdval"))
        pg.click('[data-act="preset"][data-a="6"][data-b="3"]')
        pg.wait_for_timeout(250)
        pg.click('[data-act="ssave"]')
        pg.wait_for_timeout(2200)
        sc = pg.locator('.match .sc').all_inner_texts()[:2]
        check("6:3 점수 보임", sc == ["6", "3"], sc)
        check("이긴 편 강조", "win" in pg.locator(".match").first.get_attribute("class") or
              pg.locator(".match .mr.win").count() == 1, pg.locator(".match .mr.win").count())
        check("순위표 반영", ">1<" in pg.content() or "top1" in pg.content())
        pg.screenshot(path=str(SHOTS / "13_scored.png"), full_page=True)

        print("\n[6] 개인 전적 반영")
        pg.click('[data-act="tab"][data-tab="people"]')
        pg.wait_for_timeout(700)
        people = pg.inner_text("#app")
        check("개인 탭에 1경기", "1경기" in people, people[:160])
        pg.screenshot(path=str(SHOTS / "14_people_after.png"), full_page=True)

        print("\n[7] 마감")
        pg.click('[data-act="tab"][data-tab="today"]')
        pg.wait_for_timeout(400)
        pg.click('[data-act="toggleStatus"]')
        pg.wait_for_timeout(400)
        pg.click('[data-act="confirmYes"]')
        pg.wait_for_timeout(1800)
        check("마감 표시", "마감" in pg.inner_text("#app")[:400])

        print("\n[8] 원복 — 회차 삭제")
        pg.click('[data-act="sessEdit"]')
        pg.wait_for_timeout(400)
        pg.click('[data-act="askDeleteSession"]')
        pg.wait_for_timeout(400)
        pg.click('[data-act="confirmYes"]')
        pg.wait_for_timeout(2500)
        check("기록 목록으로 복귀", "월례회 기록" in pg.inner_text("#app"))
        pg.locator('[data-act="open"]').first.click()
        pg.wait_for_timeout(1500)
        check("12월 회차로 복귀", "12월 월례회" in pg.inner_text(".hero-title"), pg.inner_text("#app")[:120])
        check("대진 없음", pg.locator('[data-act="match"]').count() == 0)
        pg.screenshot(path=str(SHOTS / "15_restored.png"), full_page=True)

        print("\n[9] 나가기")
        pg.click("#authBtn")
        pg.wait_for_timeout(600)
        check("열람 배지로", "열람" in pg.inner_text("#modeBadge"))
        pg.screenshot(path=str(SHOTS / "16_logged_out.png"), full_page=True)

        b.close()
    srv.shutdown()

    print("\n콘솔 예외:", len(errors))
    for e in errors[:5]:
        print("  -", e)
    print("결과: %d 통과 / %d 실패" % (passed, failed))
    return 0 if failed == 0 and not errors else 1


if __name__ == "__main__":
    sys.exit(main())
