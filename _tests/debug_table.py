import pathlib, threading, http.server, socketserver, json, sys
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
PORT = 8766

class H(http.server.SimpleHTTPRequestHandler):
    def __init__(self,*a,**kw): super().__init__(*a, directory=str(ROOT), **kw)
    def log_message(self,*a): pass

socketserver.TCPServer.allow_reuse_address = True
srv = socketserver.TCPServer(("127.0.0.1", PORT), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width":430,"height":950})
    pg.goto(f"http://127.0.0.1:{PORT}/", wait_until="networkidle")
    pg.wait_for_selector(".hero-title")
    html = pg.inner_html("table.tbl")
    print(html[:1200])
    js = pg.evaluate("""() => {
      const t = document.querySelector('table.tbl tbody');
      return t ? Array.from(t.rows).slice(0,3).map(r => Array.from(r.cells).map(c=>c.textContent)) : null;
    }""")
    print(json.dumps(js, ensure_ascii=False))
    b.close()
srv.shutdown()
