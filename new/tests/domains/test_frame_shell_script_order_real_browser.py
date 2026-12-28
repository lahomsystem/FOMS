"""갈아 끼운 화면의 스크립트가 진짜 크롬에서 적힌 차례대로 도는지, 옛 셸과 새 셸을 견준다.

화면 조각에는 옛 화면 스크립트(``defer``)와 새 묶음(``type="module"``)이 섞여 있다. 앞에 적힌 것일수록 늦게 받게 해서,
받은 차례가 아니라 적힌 차례로 도는지 본다. 크롬이나 node 꾸러미가 없는 곳에서는 건너뛴다.
"""
from __future__ import annotations

import shutil
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

sync_api = pytest.importorskip("playwright.sync_api")

ROOT = Path(__file__).resolve().parents[2]
NEW = ROOT / "frontend/frame/shell/scripts.ts"
#: 새 코드를 옛 코드와 같은 이름으로 꺼낸다.
NEW_PAGE = "<script type='module'>import * as made from '/made.js'; window.made = made;</script>"
TO_JS = """
import { readFileSync } from 'node:fs';
import { transformWithOxc } from 'vite';
const file = process.argv[1];
process.stdout.write((await transformWithOxc(readFileSync(file, 'utf8'), file)).code);
"""
#: 주소와, 받는 데 걸리는 시간(ms).
WAITS = {"/1-old.js": 400, "/2-new.js": 300, "/3-old.js": 200, "/4-shared.js": 100, "/5-old.js": 0}
LAST = "/5-old.js"
PIECE = """
<script src="/1-old.js" defer></script>
<script type="module" src="/2-new.js"></script>
<script src="/3-old.js" defer></script>
<script type="module" src="/4-shared.js" data-foms-run-once></script>
<script src="/5-old.js" defer></script>
"""
SWAP = """(html) => {
  window.ran = [];
  const main = document.getElementById('main-content');
  window.made.ensureExecutedScriptRegistry();
  main.innerHTML = html;
  window.made.activateScripts(main);
}"""


def _old_js() -> str:
    text = (ROOT / "static/js/runtime/erp-shell.js").read_text(encoding="utf-8")
    head, tail = text.rsplit("})();", 1)
    return f"{head}window.made = {{ ensureExecutedScriptRegistry, activateScripts }};}})();{tail}"


def _new_js() -> str:
    node = shutil.which("node")
    if not node or not (ROOT / "node_modules/vite").is_dir():
        pytest.skip("node 꾸러미 없음")
    done = subprocess.run([node, "--input-type=module", "-e", TO_JS, str(NEW)], cwd=ROOT, capture_output=True, encoding="utf-8", check=True)
    return done.stdout


class _Site(BaseHTTPRequestHandler):
    """화면 하나와 스크립트를 내주는 작은 서버. 스크립트는 정해 둔 만큼 늦게 준다."""

    page = ""
    files: dict[str, str] = {}

    def do_GET(self) -> None:
        time.sleep(WAITS.get(self.path, 0) / 1000)
        body = self.page if self.path == "/" else self.files.get(self.path, f"window.ran.push('{self.path}');")
        self.send_response(200)
        self.send_header("Content-Type", "text/html" if self.path == "/" else "text/javascript")
        self.end_headers()
        self.wfile.write(body.encode())

    def log_message(self, *_words) -> None:
        """시험 결과에 요청 기록을 섞지 않는다."""


def _runs(browser, head: str, files: dict[str, str]) -> list[list[str]]:
    """같은 조각을 두 번 끼우고, 그때마다 돈 스크립트를 차례대로 돌려준다."""
    site = type("Site", (_Site,), {"page": f"<!doctype html>{head}<main id='main-content'></main>", "files": files})
    server = ThreadingHTTPServer(("127.0.0.1", 0), site)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    page = browser.new_page()
    try:
        page.goto(f"http://127.0.0.1:{server.server_port}/")
        page.wait_for_function("() => window.made")
        rounds = []
        for _ in range(2):
            page.evaluate(SWAP, PIECE)
            page.wait_for_function("(last) => window.ran.includes(last)", arg=LAST)
            rounds.append(page.evaluate("window.ran"))
        return rounds
    finally:
        page.close()
        server.shutdown()
        server.server_close()


def test_scripts_run_in_written_order_like_the_old_shell() -> None:
    new_js = _new_js()
    with sync_api.sync_playwright() as pw:
        try:
            browser = pw.chromium.launch()
        except sync_api.Error as exc:
            pytest.skip(f"크롬 없음: {exc}")
        try:
            old = _runs(browser, "<script defer src='/made.js'></script>", {"/made.js": _old_js()})
            new = _runs(browser, NEW_PAGE, {"/made.js": new_js})
        finally:
            browser.close()
    assert new == old
    # 같은 주소의 module 은 브라우저가 문서마다 한 번만 돌린다. 옛 화면 스크립트는 갈아 끼울 때마다 돈다.
    assert new == [list(WAITS), ["/1-old.js", "/3-old.js", "/5-old.js"]]
