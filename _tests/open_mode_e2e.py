"""부곡 SK 테니스 — 열린 상태(무PIN)와 잠금 토글 검증

    python3 _tests/open_mode_e2e.py

1. 열린 상태: 배지 '누구나 편집', PIN 없이 출석·새 회차·대진·점수
2. 잠그기: 회원 탭 → PIN 정하고 잠그기 → '회장단 편집 중'
3. 다른 사람(새 브라우저): 쓰기 시도 → PIN 창(401)
4. 풀기: PIN 로그인 → 잠금 풀기 → '누구나 편집'
끝나면 서버는 다시 '열림'으로 돌아간다.
"""
import json
import pathlib
import sys
import threading
import http.server
import socketserver
import urllib.request

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
PORT = 8758
SHOTS = ROOT / "screenshots"
SHOTS.mkdir(exist_ok=True)
API = "https://tygoqtirwodclwdnyfaw.supabase.co/functions/v1/tennis-api"
PIN = "2027"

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


def post(body, pin=None):
    data = json.dumps(body).encode()
    headers = {"Content-Type": "application/json"}
    if pin:
        headers["x-tennis-pin"] = pin
    req = urllib.request.Request(API, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode())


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
    url = f"http://127.0.0.1:{PORT}/"

    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 430, "height": 950}, device_scale_factor=2)
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.goto(url, wait_until="networkidle")
        pg.wait_for_selector(".hero-title")

        print("\n[1] 열린 상태")
        check("배지 '누구나 편집'", "누구나 편집" in pg.inner_text("#modeBadge"), pg.inner_text("#modeBadge"))
        pg.click('[data-act="attend"]')
        pg.wait_for_timeout(600)
        check("PIN 없이 출석 창", pg.is_visible(".switch") and not pg.is_visible("#pinInput"))
        pg.click('.x[data-act="mclose"]')
        pg.wait_for_timeout(300)

        print("\n[2] PIN 없이 기록")
        pg.click('.row [data-act="new"]')
        pg.wait_for_timeout(400)
        pg.fill("#fTitle", "[테스트] 무PIN 검증")
        pg.click('[data-act="createSession"]')
        pg.wait_for_timeout(2600)
        check("회차 열림", "무PIN 검증" in pg.inner_text(".hero-title"), pg.inner_text("#app")[:80])
        pg.click('[data-act="gen"]')
        pg.wait_for_timeout(500)
        pg.click('[data-act="doGenerate"]')
        pg.wait_for_timeout(2600)
        check("대진 생성", pg.locator('[data-act="match"]').count() > 0, pg.locator('[data-act="match"]').count())
        pg.locator('[data-act="match"]').first.click()
        pg.wait_for_timeout(500)
        pg.click('[data-act="preset"][data-a="6"][data-b="2"]')
        pg.wait_for_timeout(200)
        pg.click('[data-act="ssave"]')
        pg.wait_for_timeout(2200)
        check("점수 저장", pg.locator(".match .sc").all_inner_texts()[:2] == ["6", "2"],
              pg.locator(".match .sc").all_inner_texts()[:2])
        pg.screenshot(path=str(SHOTS / "20_open_edit.png"), full_page=True)

        print("\n[3] 원복")
        pg.click('[data-act="sessEdit"]')
        pg.wait_for_timeout(400)
        pg.click('[data-act="askDeleteSession"]')
        pg.wait_for_timeout(400)
        pg.click('[data-act="confirmYes"]')
        pg.wait_for_timeout(2500)
        check("12월로 복귀", "12월 월례회" in (pg.inner_text("#app")[:400] if pg.locator(".hero-title").count() == 0 else pg.inner_text(".hero-title")))

        print("\n[4] 잠그기")
        pg.click('[data-act="tab"][data-tab="roster"]')
        pg.wait_for_timeout(500)
        check("잠금 카드 보임", "PIN 정하고 잠그기" in pg.inner_text("#app"))
        pg.click('[data-act="lockOn"]')
        pg.wait_for_timeout(400)
        pg.fill("#lp1", PIN)
        pg.fill("#lp2", PIN)
        pg.click('[data-act="doLock"]')
        pg.wait_for_timeout(2500)
        check("배지 '회장단 편집 중'", "회장단 편집 중" in pg.inner_text("#modeBadge"), pg.inner_text("#modeBadge"))
        pg.screenshot(path=str(SHOTS / "21_locked.png"), full_page=True)

        print("\n[5] 다른 사람 — PIN 없이 쓰기 막힘")
        code, body = post({"action": "session_add", "title": "무단"})
        check("쓰기 401", code == 401 and body.get("need") == "pin", (code, body))
        ctx2 = b.new_context(viewport={"width": 390, "height": 844})
        p2 = ctx2.new_page()
        p2.goto(url, wait_until="networkidle")
        p2.wait_for_selector(".hero-title")
        check("남은 사람은 '열람 중'", "열람 중" in p2.inner_text("#modeBadge"), p2.inner_text("#modeBadge"))
        p2.click('[data-act="attend"]')
        p2.wait_for_timeout(600)
        check("누르면 PIN 창", p2.is_visible("#pinInput"))
        p2.screenshot(path=str(SHOTS / "22_other_pin.png"))
        ctx2.close()

        print("\n[6] 풀기")
        pg.click("#authBtn")  # 나가기
        pg.wait_for_timeout(800)
        pg.click("#authBtn")  # 회장단 로그인
        pg.wait_for_timeout(400)
        pg.fill("#pinInput", PIN)
        pg.click('[data-act="pinGo"]')
        pg.wait_for_timeout(2200)
        check("PIN 로그인", "회장단 편집 중" in pg.inner_text("#modeBadge"), pg.inner_text("#modeBadge"))
        pg.click('[data-act="tab"][data-tab="roster"]')
        pg.wait_for_timeout(400)
        pg.click('[data-act="unlock"]')
        pg.wait_for_timeout(400)
        pg.click('[data-act="confirmYes"]')
        pg.wait_for_timeout(2500)
        check("다시 '누구나 편집'", "누구나 편집" in pg.inner_text("#modeBadge"), pg.inner_text("#modeBadge"))
        pg.screenshot(path=str(SHOTS / "23_unlocked.png"), full_page=True)

        b.close()
    srv.shutdown()

    # 안전망 — 무슨 일이 있어도 열린 상태로
    code, body = post({"action": "lock", "mode": "open"}, pin=PIN)
    print("\n마무리 잠금상태 확인:", code, body.get("admin_mode"))

    print("콘솔 예외:", len(errors))
    for e in errors[:5]:
        print("  -", e)
    print("결과: %d 통과 / %d 실패" % (passed, failed))
    return 0 if failed == 0 and not errors else 1


if __name__ == "__main__":
    sys.exit(main())
