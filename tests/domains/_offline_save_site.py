"""끊긴 동안 저장 시험이 함께 쓰는 가짜 서버와 화면.

서버는 답을 마음대로 바꿀 수 있는 가짜이고, 화면이 싣는 스크립트와 CSRF 감싸개는 저장소의 진짜 파일이다.
"""

from __future__ import annotations

import http.server
import json
import re
import threading
import time
from pathlib import Path

import pytest

sync_api = pytest.importorskip("playwright.sync_api")

ROOT = Path(__file__).resolve().parents[2]
JS = ROOT / "static/js/foms"
SCRIPTS = ("sync.js", "offline-queue.js", "foms-write.js", "draft.js", "draft-device.js",
           "wizard.js", "draft_resume.js")
AUTOSAVE = "erp-order-autosave.js"
DRAFT_API = "/api/erp/order-draft"
ORDER_API = "/api/orders/erp/draft/autosave"
HOUR = 3600 * 1000
OFFLINE_TEXT = "네트워크 오류가 발생했습니다. 다시 시도하세요."

SHELL_SCRIPTS = "".join(f"<script src='/{name}'></script>" for name in SCRIPTS[:3])

# 주소에 ?ask 를 붙이면 [복구]를 저절로 누르지 않는다.
WIZARD = """
<div id="w" data-draft-key="k1"><textarea id="f" data-wizard-field="notes"></textarea></div>
<span id="foms-wizard-autosave">✓ 자동저장됨</span>
<script src="/draft.js"></script><script src="/draft-device.js"></script>
<script>
  window.conflicts = 0;
  var f = document.getElementById('f');
  window.client = new FomsDraftClient(document.getElementById('w'), {
    getPayload: function () { return { schema_version: 1, step: 1, data: { notes: f.value } }; },
    getStep: function () { return 1; },
    onConflict: function (r) { window.conflicts++; window.theirs = r; },
    onRecovered: function (r) { f.value = r.payload.data.notes; }
  });
  client.bindAutosave();
  client.markBaseline();
  client.load().then(function (r) {
    window.offered = r;
    if (location.search !== '?ask') client.applyRemote(r);
    window.loaded = true;
  });
</script>
"""

ORDER = f"""
<div id="erp-order"><textarea id="erp-notes"></textarea></div>
<script>
  window.ERP_ORDER_ENABLED = true;
  window.isErpOrderDraftMode = function () {{ return true; }};
</script>
<script src="/{AUTOSAVE}"></script>
"""

RECORDS = """(add) => new Promise((done, fail) => {
  const q = indexedDB.open('foms-offline-v1', 1);
  q.onupgradeneeded = () => q.result.createObjectStore('pending-writes', {keyPath: 'id', autoIncrement: true});
  q.onerror = () => fail(q.error);
  q.onsuccess = () => {
    const tx = q.result.transaction('pending-writes', 'readwrite');
    const store = tx.objectStore('pending-writes');
    (add || []).forEach((r) => store.add(r));
    const all = store.getAll();
    tx.oncomplete = () => { q.result.close(); done(all.result); };
  };
})"""

# window.stuck 이 참인 동안 기기 저장소가 끝내 답하지 않게 한다.
STUCK = """<script>
  (function () {
    var open = IDBFactory.prototype.open, begin = IDBDatabase.prototype.transaction;
    function silent() { return {}; }
    var store = { add: silent, put: silent, get: silent, getAll: silent, delete: silent, openCursor: silent };
    IDBFactory.prototype.open = function () { return window.stuck ? {} : open.apply(this, arguments); };
    IDBDatabase.prototype.transaction = function () {
      return window.stuck ? { objectStore: function () { return store; } } : begin.apply(this, arguments);
    };
  })();
</script>"""


class Site:
    """화면과 저장 주소를 함께 내주는 가짜 서버. 받은 저장은 ``seen`` 에 차례대로 쌓인다."""

    def __init__(self) -> None:
        text = (ROOT / "templates/partials/shared/csrf_bootstrap.html").read_text(encoding="utf-8")
        self.csrf = re.search(r"<script>(.*?)</script>", text, re.S).group(1)
        self.seen: list[dict] = []
        self.answers: dict[str, int] = {}
        self.drafts: dict[str, dict] = {}
        self.logged_out: bool | str = False
        self.lose = self.html = False  # 저장하고 답을 끊기 · 재시작 중인 서버의 HTML 502
        self.slow = 0.0  # 초안 저장에 늦게 답하는 초
        self.page_slow = 0.0  # 화면을 늦게 주는 초
        self.subject = "7"
        self.stuck = False  # 기기 저장소가 처음부터 답하지 않는 화면
        self.missing: tuple[str, ...] = ()  # 받지 못한 스크립트
        self.scripts = SHELL_SCRIPTS
        self.pages = {"/wizard": WIZARD, "/order": ORDER}
        self.clock = 0
        site = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                site.get(self)

            def do_PUT(self) -> None:
                site.write(self)

            do_POST = do_DELETE = do_PUT

            def log_message(self, *args: object) -> None:
                """시험 출력에 접속 기록을 남기지 않는다."""

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    @staticmethod
    def reply(req, status: int, body: object, headers: dict | None = None) -> None:
        html = isinstance(body, str)
        raw = body.encode() if html else json.dumps(body).encode()
        req.send_response(status)
        req.send_header("Content-Type", "text/html; charset=utf-8" if html else "application/json")
        req.send_header("Content-Length", str(len(raw)))
        for name, value in (headers or {}).items():
            req.send_header(name, value)
        req.end_headers()
        req.wfile.write(raw)

    def get(self, req) -> None:
        path = req.path.split("?")[0]
        if path[1:] in self.missing:
            return self.reply(req, 404, "")
        if path[1:] in SCRIPTS:
            body = (JS / path[1:]).read_text(encoding="utf-8")
            return self.reply(req, 200, body, {"X-Script": "1"})
        if path == "/" + AUTOSAVE:
            body = (JS.parent / "orders" / AUTOSAVE).read_text(encoding="utf-8")
            return self.reply(req, 200, body)
        if path == DRAFT_API:
            return self.reply(req, 200, {"success": True, "draft": self.drafts.get("k1")})
        if path == "/login":
            return self.reply(req, 200, "<!doctype html>login")
        time.sleep(self.page_slow)
        page = (
            "<!doctype html><meta charset=utf-8><meta name=csrf-token content=TOK>"
            f"<script>{self.csrf}</script><body data-offline-sw='true'>"
            f"<div id=foms-sw-config data-foms-subject='{self.subject}'></div>"
            "<script>window.toasts=[];window.fomsShowToast=function(t){toasts.push(t)};"
            "addEventListener('foms:sync-changed',function(){window.looked=true})</script>"
            f"{STUCK}<script>window.stuck={'true' if self.stuck else 'false'}</script>"
            f"{self.scripts}"
        )
        return self.reply(req, 200, page + self.pages.get(path, ""))

    def write(self, req) -> None:
        raw = req.rfile.read(int(req.headers.get("Content-Length") or 0))
        path = req.path.split("?")[0]
        if path == "/login":
            return self.reply(req, 405, "<!doctype html>login")
        if self.logged_out == "page":  # 다른 주소로 넘기지 않고 로그인 화면을 그대로 준다
            return self.reply(req, 200, "<!doctype html>login")
        if self.logged_out:
            return self.reply(req, 302, "", {"Location": "/login"})
        body = json.loads(raw or b"null")
        self.seen.append({
            "method": req.command, "path": path, "body": body,
            "late": req.headers.get("X-Foms-Late"), "match": req.headers.get("X-If-Match"),
            "csrf": req.headers.get("X-CSRF-Token"),
        })
        status = self.answers.get(path, 200)
        if status != 200:
            return self.reply(req, status, {"success": False, "error": "x"})
        if path == DRAFT_API and req.command == "PUT":
            return self._answer_draft(req, body)
        if path.startswith(DRAFT_API):
            self.drafts.clear()
        return self.reply(req, 200, {"success": True})

    def _answer_draft(self, req, body: dict) -> None:
        if self.html:
            return self.reply(req, 502, "<!doctype html>Bad gateway")
        if self.slow:
            time.sleep(self.slow)
        lose = self.lose
        status, answer = self._put_draft(body, req.headers.get("X-If-Match"), req.headers.get("X-Foms-Late"))
        if lose:
            req.close_connection = True
            return req.connection.close()
        return self.reply(req, status, answer)

    def _put_draft(self, body: dict, want: str | None, late: str | None) -> tuple[int, dict]:
        """진짜 서버의 규칙(order_draft_service.upsert_draft)과 같게 답한다."""
        have = self.drafts.get("k1")
        stale = have and (want != have["updated_at"] if want else late)
        if have and (stale or late) and body["payload"] == have["payload"]:
            return 200, {"success": True, "unchanged": True, "updated_at": have["updated_at"]}
        if stale:
            return 409, {"success": False, "error": "CONFLICT", "current": have}
        if not have and want and late:
            return 410, {"success": False, "error": "DRAFT_GONE"}
        self.clock += 1
        self.drafts["k1"] = {"updated_at": f"t{self.clock}", "payload": body["payload"]}
        return 200, {"success": True, "updated_at": f"t{self.clock}"}

    def written_elsewhere(self, notes: str) -> None:
        """다른 기기가 같은 초안을 고친 것처럼 만든다."""
        self.clock += 1
        self.drafts["k1"] = {"updated_at": f"t{self.clock}", "payload": {"data": {"notes": notes}}}

    def paths(self) -> list[str]:
        return [s["path"] for s in self.seen]

    def notes(self) -> str | None:
        return self.drafts["k1"]["payload"]["data"]["notes"] if self.drafts else None


@pytest.fixture(scope="module")
def browser():
    with sync_api.sync_playwright() as p:
        try:
            b = p.chromium.launch()
        except sync_api.Error as exc:  # 브라우저가 깔리지 않은 곳
            pytest.skip(f"크롬 없음: {exc}")
        yield b
        b.close()


@pytest.fixture
def site():
    s = Site()
    yield s
    s.server.shutdown()
    s.server.server_close()


@pytest.fixture
def ctx(browser):
    c = browser.new_context(service_workers="block")
    yield c
    c.close()


def open_page(ctx, site: Site, path: str = "/page", said: list | None = None):
    """화면을 연다. said 를 주면 여는 동안 뜨는 알림 글까지 거기에 모은다."""
    page = ctx.new_page()
    if said is not None:
        alerts_of(page, said)
    page.goto(site.url + path)
    if path.startswith("/wizard"):
        page.wait_for_function("window.loaded === true")
    page.wait_for_function("window.looked === true")  # 연 뒤 한 번 살펴보는 일이 끝나야 뒤와 섞이지 않는다
    return page


def left(page, add: list | None = None) -> list[dict]:
    return page.evaluate(RECORDS, add)


def press(page, *names: str) -> None:
    """끊긴 화면에서 '모아 두어도 되는' 저장을 차례대로 누른다."""
    for name in names:
        got = page.evaluate(
            "(n) => fomsMutationFetch('/save/' + n, {method: 'POST', queue: true,"
            " headers: {'Content-Type': 'application/json'}, body: '{}'})", name)
        assert got["kind"] == "queued", got


def again(page, ctx) -> None:
    """끊었다가 다시 잇고 보내기가 끝날 때까지 기다린다."""
    ctx.set_offline(True)
    page.wait_for_timeout(100)
    ctx.set_offline(False)
    page.wait_for_timeout(700)


def toasts_of(page) -> str:
    return " / ".join(page.evaluate("window.toasts"))


def rec(name: str, hours: float, **more: object) -> dict:
    return {
        "url": f"/save/{name}", "method": "POST", "headers": {}, "body": "{}",
        "createdAt": int(time.time() * 1000 - hours * HOUR), **more,
    }


def type_words(page, text: str) -> None:
    page.fill("#f", text)
    page.wait_for_timeout(1300)


def alerts_of(page, said: list | None = None) -> list[str]:
    """[확인]을 눌러야 닫히는 알림 글을 모은다. 뜨는 대로 [확인]을 누른다."""
    said = [] if said is None else said

    def press_ok(dialog) -> None:
        said.append(dialog.message)
        dialog.accept()

    page.on("dialog", press_ok)
    return said


def kept_words(page) -> list[str]:
    """기기에 남아 있는 초안 사본의 글."""
    return [json.loads(r["body"])["payload"]["data"]["notes"] for r in left(page)]


def vanish(page) -> None:
    """닫히는 탭이 스스로 저장하지 못하고 사라진 경우를 만든다."""
    page.evaluate("['online', 'blur', 'pagehide', 'beforeunload', 'visibilitychange'].forEach((n) =>"
                  " window.addEventListener(n, (e) => e.stopImmediatePropagation(), true))")
    page.close()


def status_of(page) -> str:
    return page.inner_text("#foms-wizard-autosave")
