"""OG 썸네일(1200×630) 만들기 — 밴드·카톡에 링크를 붙일 때 뜨는 카드

    python3 _build/make_og.py
"""
import pathlib
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "og-image.png"

HTML = """
<!DOCTYPE html><html><head><meta charset="utf-8">
<style>
  /* 이 환경에 설치된 한글 폰트를 이름으로 부른다(파일 경로는 Chromium 이 막는다) */
  *{margin:0;box-sizing:border-box}
  body{
    width:1200px;height:630px;
    font-family:"Noto Sans CJK KR","NanumGothic","Malgun Gothic",sans-serif;
    background:linear-gradient(150deg,#123a2b 0%,#0d2b3f 60%,#0a2130 100%);
    color:#eef6e8;position:relative;overflow:hidden;
  }
  .court{position:absolute;inset:0;opacity:.16;color:#d5ef4a}
  .in{position:relative;padding:72px 76px;height:100%;display:flex;flex-direction:column;justify-content:space-between}
  .kick{display:flex;align-items:center;gap:14px;font-size:26px;color:#cfe3c8;letter-spacing:.06em}
  .ball{width:34px;height:34px;border-radius:50%;background:#d5ef4a;position:relative}
  .ball:before,.ball:after{content:"";position:absolute;top:-3px;bottom:-3px;width:20px;border:2px solid rgba(12,33,24,.4);border-radius:50%}
  .ball:before{left:-2px;clip-path:inset(0 0 0 55%)}
  .ball:after{right:-2px;clip-path:inset(0 55% 0 0)}
  h1{font-size:88px;line-height:1.08;letter-spacing:-.03em;font-weight:800;margin:26px 0 18px}
  .sub{font-size:31px;color:#cfe3c8;line-height:1.45}
  .row{display:flex;gap:16px;margin-top:34px}
  .chip{font-size:24px;padding:10px 22px;border-radius:999px;background:rgba(213,239,74,.14);
        border:1px solid rgba(213,239,74,.4);color:#e8f9a8}
  .foot{display:flex;align-items:center;justify-content:space-between;font-size:23px;color:#9fb6a6}
  .url{font-size:24px;color:#dff58a;letter-spacing:.02em}
</style></head><body>
<svg class="court" viewBox="0 0 1200 630" preserveAspectRatio="none">
  <g fill="none" stroke="currentColor" stroke-width="3">
    <rect x="60" y="40" width="1080" height="550"/>
    <rect x="60" y="170" width="1080" height="290"/>
    <line x1="60" y1="315" x2="1140" y2="315"/>
    <line x1="600" y1="170" x2="600" y2="460"/>
    <line x1="330" y1="40" x2="330" y2="590"/>
    <line x1="870" y1="40" x2="870" y2="590"/>
  </g>
</svg>
<div class="in">
  <div>
    <div class="kick"><span class="ball"></span>부곡 SK 테니스 클럽</div>
    <h1>월례회 기록장</h1>
    <div class="sub">대진표 · 점수 · 조별 순위 · 개인 전적<br>링크만 누르면 바로 열립니다</div>
    <div class="row"><span class="chip">KDK A·B조</span><span class="chip">청백전</span><span class="chip">개인 승률</span></div>
  </div>
  <div class="foot"><span>누구나 열람 · PIN 없이 기록</span><span class="url">mujusang.github.io/sk-tennis</span></div>
</div>
</body></html>
"""

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1200, "height": 630}, device_scale_factor=1)
    tmp = ROOT / "_build" / "_og.html"
    tmp.write_text(HTML, encoding="utf-8")
    pg.goto(tmp.as_uri(), wait_until="load")
    pg.wait_for_timeout(400)
    pg.screenshot(path=str(OUT))
    b.close()
print("saved", OUT, OUT.stat().st_size)
