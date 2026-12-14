"""부곡 SK 테니스 올인원 — 화면 E2E (로컬 정적 서버 + 실제 서울 서버)

    cd work/sk-tennis
    python3 _tests/allinone_e2e.py

하는 일
  1. 로컬 index.html 을 띄워 6탭·회비·장부·운영·결산 화면을 모두 열어 본다
  2. 회비 납부 → 장부 자동 기입 → 원상복구
  3. 영수증 사진 업로드 → OCR 자동 채움 → 저장 → 삭제
  4. 결산서 인쇄 레이아웃(print 미디어) 확인
  5. 화면 갈무리를 screenshots/ 에 남긴다
"""
import json
import os
import pathlib
import sys
import time

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
SHOTS = ROOT / "screenshots"
SHOTS.mkdir(exist_ok=True)
URL = os.environ.get("URL", "http://127.0.0.1:8823/index.html")
LIVE = URL.startswith("https://")
RECEIPT = ROOT / "_tests/tmp/test_receipt.jpg"
MARK = "[시험] OCR 자동입력 "


fails = []


def check(name, cond, detail=""):
    print(("  OK  " if cond else "  FAIL") + " " + name + ((" — " + str(detail)) if detail and not cond else ""))
    if not cond:
        fails.append(name)


def main():
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                            is_mobile=True, has_touch=True)
        pg = ctx.new_page()
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.goto(URL, wait_until="networkidle")
        pg.wait_for_selector(".hero-title", timeout=20000)
        pg.wait_for_timeout(400)

        print("1) 첫 화면")
        check("6탭", len(pg.query_selector_all(".tab")) == 6, len(pg.query_selector_all(".tab")))
        check("열쇠함 2848", "2848" in pg.inner_text(".quick"))
        pg.screenshot(path=str(SHOTS / (("live_" if LIVE else "") + "30_첫화면_390.png")))

        print("2) 회비 탭")
        pg.click('[data-act="tab"][data-tab="money"]')
        pg.wait_for_timeout(300)
        t = pg.inner_text("#app")
        check("잔액 8,464,720", "8,464,720" in t)
        check("회비 부과 합계", "7,520,000" in t.replace(" ", ""), t[:200])
        pg.screenshot(path=str(SHOTS / (("live_" if LIVE else "") + "31_회비현황_390.png")), full_page=True)

        # 회원 한 명 상세
        pg.click(".mrow")
        pg.wait_for_selector(".dgrid", timeout=5000)
        check("12칸 그리드", len(pg.query_selector_all(".dgrid .dc")) == 12,
              len(pg.query_selector_all(".dgrid .dc")))
        pg.screenshot(path=str(SHOTS / (("live_" if LIVE else "") + "32_회비상세_390.png")))
        pg.click('.x[data-act="mclose"]')
        pg.wait_for_timeout(200)

        print("3) 장부 탭")
        pg.click('[data-act="mtab"][data-f="ledger"]')
        pg.wait_for_timeout(300)
        check("장부 158건", "158건" in pg.inner_text("#app"), pg.inner_text("#app")[:80])
        pg.screenshot(path=str(SHOTS / (("live_" if LIVE else "") + "33_장부_390.png")), full_page=True)

        print("4) 찬조·경조 탭")
        pg.click('[data-act="mtab"][data-f="hall"]')
        pg.wait_for_timeout(300)
        check("찬조 명예의 전당", "명예의 전당" in pg.inner_text("#app"))
        pg.screenshot(path=str(SHOTS / (("live_" if LIVE else "") + "34_찬조경조_390.png")), full_page=True)

        print("5) 영수증 OCR → 장부 저장 → 삭제")
        pg.click('[data-act="mtab"][data-f="ledger"]')
        pg.wait_for_timeout(250)
        pg.click('[data-act="ledgerNew"]')
        pg.wait_for_selector("#fPhoto", timeout=5000)
        pg.set_input_files("#fPhoto", str(RECEIPT))
        pg.wait_for_function("() => document.querySelector('#lfAmt') && document.querySelector('#lfAmt').value !== ''",
                             timeout=60000)
        pg.wait_for_timeout(300)
        amt = pg.input_value("#lfAmt")
        acc = pg.eval_on_selector("#lfAcc", "e=>e.value")
        descr = pg.input_value("#lfDescr")
        print("     OCR:", amt, acc, descr)
        check("OCR 금액 17500", amt == "17500", amt)
        pg.screenshot(path=str(SHOTS / (("live_" if LIVE else "") + "35_영수증OCR_390.png")))
        MARK = "[시험] OCR " + time.strftime("%H%M%S")
        pg.fill("#lfDescr", MARK)
        pg.click('[data-act="ledgerSave"]')
        try:
            pg.wait_for_function("(m) => document.querySelector('#app').innerText.includes(m)", arg=MARK, timeout=20000)
            saved = True
        except Exception:
            saved = False
        t = pg.inner_text("#app")
        check("OCR 장부 저장", saved, t[:100])
        pg.screenshot(path=str(SHOTS / (("live_" if LIVE else "") + "36_장부_영수증첨부_390.png")))

        # 저장한 줄 열어 영수증 사진 확인 후 삭제
        rows = pg.query_selector_all(".lrow")
        target = None
        for r in rows:
            if MARK in r.inner_text():
                target = r
                break
        check("저장 줄 찾음", target is not None)
        if target:
            target.click()
            pg.wait_for_selector("#rcpt, img.thumb", timeout=8000)
            pg.wait_for_timeout(1200)
            check("영수증 사진 표시", pg.query_selector("img.thumb") is not None)
            pg.screenshot(path=str(SHOTS / (("live_" if LIVE else "") + "37_영수증보기_390.png")))
            pg.click('[data-act="ledgerDel"]')
            pg.wait_for_timeout(200)
            pg.click('[data-act="confirmYes"]')
            try:
                pg.wait_for_function("(m) => !document.querySelector('#app').innerText.includes(m)", arg=MARK, timeout=20000)
                gone = True
            except Exception:
                gone = False
            check("시험 줄 삭제", gone)

        print("6) 연말 결산서")
        pg.click('[data-act="mtab"][data-f="report"]')
        pg.wait_for_timeout(250)
        pg.click('[data-act="openReport"]')
        pg.wait_for_selector(".rep", timeout=8000)
        t = pg.inner_text(".rep")
        check("결산서 제목", "결산 보고" in t)
        check("결산서 잔액", "8,464,720" in t)
        pg.screenshot(path=str(SHOTS / (("live_" if LIVE else "") + "38_결산서_390.png")), full_page=True)
        pg.emulate_media(media="print")
        pg.wait_for_timeout(200)
        pg.screenshot(path=str(SHOTS / (("live_" if LIVE else "") + "39_결산서_인쇄_390.png")), full_page=True)
        pg.pdf(path=str(SHOTS / (("live_" if LIVE else "") + "39_결산서.pdf")), format="A4", print_background=True)
        pg.emulate_media(media="screen")
        check("인쇄 PDF 생성", (SHOTS / (("live_" if LIVE else "") + "39_결산서.pdf")).exists() and (SHOTS / (("live_" if LIVE else "") + "39_결산서.pdf")).stat().st_size > 8000)

        print("7) 운영 탭")
        pg.click('[data-act="tab"][data-tab="ops"]')
        pg.wait_for_timeout(300)
        t = pg.inner_text("#app")
        check("문서함 4건", "회칙" in t and "정기총회" in t and "입대의" in t)
        pg.screenshot(path=str(SHOTS / (("live_" if LIVE else "") + "40_운영_390.png")), full_page=True)
        # 문서 열기
        docs = pg.query_selector_all(".mrow")
        docs[0].click()
        pg.wait_for_selector(".docbody", timeout=8000)
        pg.wait_for_timeout(500)
        body = pg.inner_text(".docbody")
        check("회칙 전문", "제 1 조" in body and "부곡SK아파트 테니스클럽" in body, body[:120])
        pg.screenshot(path=str(SHOTS / (("live_" if LIVE else "") + "41_문서_회칙_390.png")))
        pg.click('.x[data-act="mclose"]')
        pg.wait_for_timeout(200)

        print("8) 개인(마이 라커룸)")
        pg.click('[data-act="tab"][data-tab="people"]')
        pg.wait_for_timeout(300)
        pg.click(".prow")
        pg.wait_for_selector(".dgrid", timeout=6000)
        t = pg.inner_text("#modal")
        check("개인 모달 회비", "2026년 회비" in t, t[:120])
        pg.screenshot(path=str(SHOTS / (("live_" if LIVE else "") + "42_개인_라커룸_390.png")))
        pg.click('.x[data-act="mclose"]')

        print("9) 회원 탭")
        pg.click('[data-act="tab"][data-tab="roster"]')
        pg.wait_for_timeout(300)
        check("회원 26명", "26명 사용 중" in pg.inner_text("#app"))
        pg.screenshot(path=str(SHOTS / (("live_" if LIVE else "") + "43_회원_390.png")), full_page=True)

        print("10) 데스크톱")
        ctx2 = b.new_context(viewport={"width": 1180, "height": 900})
        pg2 = ctx2.new_page()
        pg2.on("pageerror", lambda e: errors.append(str(e)))
        pg2.goto(URL, wait_until="networkidle")
        pg2.wait_for_selector(".hero-title", timeout=20000)
        pg2.wait_for_timeout(400)
        pg2.screenshot(path=str(SHOTS / (("live_" if LIVE else "") + "44_데스크톱_첫화면.png")))
        pg2.click('[data-act="tab"][data-tab="money"]')
        pg2.wait_for_timeout(400)
        pg2.screenshot(path=str(SHOTS / (("live_" if LIVE else "") + "45_데스크톱_회비.png")), full_page=True)
        ctx2.close()

        print("pageerror:", errors)
        check("JS 오류 없음", not errors, errors[:3])
        b.close()

    print("\n실패:", fails if fails else "없음")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
