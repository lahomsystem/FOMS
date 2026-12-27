"""도면 상세 화면을 눌러 보는 손. 주문을 여는 일, 파일을 넣는 일과 화면 글로는 보이지 않는 것을 적는 일을 맡는다.

화면을 옮겨 적은 줄에 나오지 않는 것이 있다. 올린 파일의 내용 · 펜으로 그은 그림 · 저장 요청이 나간 차례 · 화면이 새로 뜨며 사라진
알림이다. 이런 것은 장면마다 여기서 따로 적는다. 도면 상세의 옛 코드를 지울 때 함께 지운다.
"""
from __future__ import annotations

import base64
import email
import email.policy
import hashlib
import re
import struct
import time
from collections import Counter
from collections.abc import Callable
from typing import Any

from tools.qa.behave.tab import MISSED, Look, Tab
from tools.qa.fixtures.drawing_desk import sheet_png
from tools.qa.page_text import Screen

BENCH = "/erp/drawing-workbench"
#: 파일을 실어 보내는 길. 도구가 본문을 글자로 적으면 그림이 깨진 글자로 남으므로, 여기서 칸마다 크기와 지문으로 적는다.
FILE_ROADS = ("/attachments", "/drawing-gateway-upload", "/drawing/as/files", "/final-pen", "/upload")
#: 두 화면이 단추에 일을 거는 방법. 옛 화면은 태그에 적은 `onclick` · `onchange`, 새 화면은 `data-dw-act` 다. 눈에 보이지 않는다.
#: class · style 은 새 화면이 이름을 바꿔 달기도 해서 글자로는 견주지 않고, 요소마다 계산된 모양(`styled`)으로 견준다.
UNSEEN = ("class", "style", "hidden", "onclick", "onchange", "data-dw-act")
LOOK = Look(
    page=BENCH,
    screen=Screen(
        whole=(".erp-pro", ".foms-drawing-handoff", ".modal.show", "dialog[open]", "[data-dwrd-root]", "#global-image-viewer", ".offcanvas.show"),
        unseen=UNSEEN, styled=True, history=True),
    quiet=("/api/notices", "notif", "favicon", *FILE_ROADS),
    rest=900)

#: 문서가 뜨기 전에 넣는 글. 시간에 기대어 달라지던 것을 멈춘다.
#: - 2~12초 뒤에 하기로 걸어 둔 일(떠 있는 알림이 지는 일 · 강조가 풀리는 일 · 되묻는 일)은 장면을 적은 뒤에 한다. 10초가 넘는 것은
#:   답이 늦을 때 끊는 일이라 하지 않는다.
#: - 무작위 수는 늘 같은 차례로 나온다. 저장 요청의 중복을 막는 번호에 쓰이므로 새로 뜬 화면에서도 앞의 차례를 이어 가고, 도면 코드가
#:   뽑는 것과 다른 코드가 뽑는 것을 따로 센다. 브라우저가 지어 주는 고유 번호도 차례대로 준다(요청의 지문에 들어가 DB 에 남는다). 느린 화면을 재는 표본은 뽑히지 않는다.
#: - 여러 파일을 한꺼번에 올리면 먼저 닿는 것이 그때그때 달라 파일 번호가 뒤바뀐다. 앞 파일이 다 올라간 뒤에 다음 것을 보낸다.
#: - 저장하고 곧바로 새로 뜨는 화면은 알림이 떴다가 바로 사라진다. 떴던 글을 모아 두었다가 장면을 적을 때 함께 적는다.
STEADY = r"""(() => {
  if (window.qaLate || window.top !== window) return;
  Math.random = () => { const from = new Error().stack.split('\n')[2] || ''; if (/rum-/.test(from)) return 0.99;
    const who = /drawing|\/dist\//.test(from) ? 'qaDiceDrawing' : 'qaDice', nth = Number(sessionStorage.getItem(who) || 0) + 1; sessionStorage.setItem(who, nth);
    let t = Math.imul(SEED * 7919 + nth * 0x6D2B79F5, 1) | 0; t = Math.imul(t ^ (t >>> 15), 1 | t);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  crypto.randomUUID = () => { const nth = Number(sessionStorage.getItem('qaKey') || 0) + 1; sessionStorage.setItem('qaKey', nth);
    return `00000000-0000-4000-8000-${(SEED * 65536 + nth).toString(16).padStart(12, '0').slice(-12)}`; };
  const soon = window.setTimeout.bind(window), drop = window.clearTimeout.bind(window), late = new Map(); let count = 0;
  window.setTimeout = (work, ms, ...rest) => {
    if (typeof work !== 'function' || !(ms >= 2000 && ms <= 12000)) return soon(work, ms, ...rest);
    const id = -1 - ++count; late.set(id, [() => work(...rest), ms]); return id;
  };
  window.clearTimeout = id => (late.delete(id) ? undefined : drop(id));
  window.qaLate = () => { for (const [id, [work, ms]] of [...late].sort((a, b) => a[1][1] - b[1][1])) if (ms < 10000 && late.delete(id)) work(); };
  const SAID = '.alert, .toast, [role=alert], [role=status], [class*=toast]';
  const keep = node => { const found = node.matches?.(SAID) ? [node] : [...(node.querySelectorAll?.(SAID) || [])];
    const words = found.map(one => one.textContent.replace(/\s+/g, ' ').trim()).filter(Boolean);
    if (words.length) sessionStorage.setItem('qaSaid', JSON.stringify([...JSON.parse(sessionStorage.getItem('qaSaid') || '[]'), ...words])); };
  const watch = () => new MutationObserver(all => all.forEach(one => one.addedNodes.forEach(node =>
    keep(node.nodeType === 1 ? node : node.parentElement?.closest(SAID) || node)))).observe(document.body, {childList: true, subtree: true});
  window.addEventListener('load', watch);
  const go = XMLHttpRequest.prototype.send, open = XMLHttpRequest.prototype.open; let turn = Promise.resolve();
  XMLHttpRequest.prototype.open = function (way, road, ...rest) { this.qaFile = /\/attachments$/.test(road); return open.call(this, way, road, ...rest); };
  XMLHttpRequest.prototype.send = function (body) { if (!this.qaFile) return go.call(this, body);
    turn = turn.then(() => new Promise(done => { this.addEventListener('loadend', done); go.call(this, body); })); };
  const ask = window.fetch.bind(window);
  window.fetch = (road, how) => { if (!(how?.body instanceof FormData && [...how.body.values()].some(one => one instanceof File))) return ask(road, how);
    const said = turn.then(() => ask(road, how)); turn = said.catch(() => undefined); return said; };
})();"""
SAID = "() => { const said = JSON.parse(sessionStorage.getItem('qaSaid') || '[]'); sessionStorage.removeItem('qaSaid'); return said; }"
#: 펜으로 긋는 자리의 그림. 요소가 아니라 그림이라 옮겨 적은 줄에 나오지 않는다.
CANVASES = "() => [...document.querySelectorAll('canvas')].filter(one => one.width && one.checkVisibility()).map(one => [one.id || one.className, one.toDataURL()])"
ASK = """async ([method, road, body]) => { const said = await fetch(road, {method, headers: {'Content-Type': 'application/json'}, body: body ? JSON.stringify(body) : undefined});
  return [said.status, await said.text()]; }"""
SEND_FILE = """async ([road, name, type, body, fields]) => { const form = new FormData();
  form.append('file', new File([Uint8Array.from(atob(body), c => c.charCodeAt(0))], name, {type}));
  for (const [key, value] of Object.entries(fields)) form.append(key, value);
  const said = await fetch(road, {method: 'POST', body: form}); return [said.status, await said.text()]; }"""
#: 저장된 주문을 받아 `edit` 로 고쳐 다시 넣는다. 주문 고치는 화면이 쓰는 길과 같다.
EDIT_ORDER = """async ([order, day, spec]) => { const road = `/api/orders/${order}/structured`, now = await (await fetch(road)).json(), sd = now.structured_data;
  sd.items.forEach((item, nth) => { if (day && nth) item.construction_date = day; if (spec && !nth) Object.assign(item, spec); });
  const said = await fetch(road, {method: 'PUT', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({structured_data: sd})});
  return [said.status, await said.text()]; }"""
#: 파일을 칸에 넣거나 끌어다 놓는다. 화면이 파일의 고친 시각을 이름표로 쓰므로 그 시각을 정해 둔다.
GIVE = """([target, files, dropped]) => { const bag = new DataTransfer(), where = document.querySelector(target);
  for (const [name, type, body] of files) bag.items.add(new File([Uint8Array.from(atob(body), c => c.charCodeAt(0))], name, {type, lastModified: 1765843200000}));
  if (dropped) for (const kind of ['dragenter', 'dragover', 'drop']) where.dispatchEvent(new DragEvent(kind, {bubbles: true, cancelable: true, dataTransfer: bag}));
  else { where.files = bag.files; for (const kind of ['input', 'change']) where.dispatchEvent(new Event(kind, {bubbles: true})); } }"""
#: 화면과 상관없이 셸이 보내는 것.
OTHERS = ("notif", "/api/notices", "/api/foms/rum")
#: 마지막 요청 뒤에 · 화면이 새로 뜬 뒤에 이만큼(초) 조용해야 적는다. 저장한 뒤 스스로 새로 뜨는 화면은 언제 뜰지 알 수 없다.
STILL, AFTER_LOAD, STILL_LIMIT = 0.5, 1.8, 12.0
#: 서버마다 지금까지 연 장면의 수.
SCENES: Counter[str] = Counter()

File = tuple[str, str, bytes]


def picture(name: str, shade: int, size: tuple[int, int] = (640, 420)) -> File:
    """올려 볼 도면 그림."""
    return name, "image/png", sheet_png(shade, size)


#: 올려 볼 PDF. 한 장짜리 빈 종이다.
PDF: File = ("plan.pdf", "application/pdf", b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
             b"3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 300 200]>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF")
WORDS: File = ("memo.txt", "text/plain", "도면이 아닌 글".encode())


def print_of(data: bytes) -> str:
    """파일의 크기와 내용의 지문. 도구가 무작위 번호로 보고 지우지 않게 지문은 짧게 자른다."""
    size = "x".join(str(n) for n in struct.unpack(">II", data[16:24])) + " " if data[:4] == b"\x89PNG" else ""
    return f"{size}{len(data)}바이트 {hashlib.sha256(data).hexdigest()[:20]}"


def carried(request: Any) -> str:
    """파일을 실어 보낸 요청의 칸을 보낸 차례대로. 파일은 이름 · 종류 · 크기 · 지문으로 적는다."""
    kind = request.headers.get("content-type", "")
    body = request.post_data_buffer or b""
    if "multipart" not in kind:
        return body.decode("utf-8", "replace")
    parts = email.message_from_bytes(f"Content-Type: {kind}\r\n\r\n".encode() + body, policy=email.policy.HTTP)
    said = []
    for part in parts.iter_parts():
        name, data = part.get_param("name", header="content-disposition"), part.get_payload(decode=True)
        named = part.get_filename()
        text = f"{named} {part.get_content_type()} {print_of(data)}" if named else data.decode("utf-8", "replace")
        said.append(f"{name}={text}")
    return re.sub(r"(al_\d{13}_)[0-9a-f]{4,16}", r"\1RANDOM", " ".join(said))  # AS 기록의 번호는 서버가 그때그때 짓는다


class Desk:
    """도면 상세를 연 탭 하나."""

    def __init__(self, tab: Tab) -> None:
        self.tab = tab
        self._writes: list[str] = []
        # 장면마다 다른 무작위 수를 쓴다. 앞 장면과 같은 번호로 저장하면 서버가 같은 요청을 두 번 받은 것으로 본다.
        SCENES[tab.base] += 1
        tab.context.add_init_script(STEADY.replace("SEED", str(SCENES[tab.base])))
        tab.page.on("request", self._note_request)
        self._busy_until = 0.0
        for event in ("request", "requestfinished", "requestfailed"):
            tab.page.on(event, lambda _: self._stir(STILL))
        tab.page.on("load", lambda _: self._stir(AFTER_LOAD))

    @property
    def page(self) -> Any:
        return self.tab.page

    def _note_request(self, request: Any) -> None:
        """저장 요청은 나간 차례대로, 파일을 싣는 길은 읽기까지 모은다."""
        road = request.url.removeprefix(self.tab.base)
        if road.startswith(("http", "blob:", "data:")) or any(part in road for part in OTHERS):
            return
        files = any(part in road for part in FILE_ROADS)
        if request.method != "GET":
            self._writes.append(f"{request.method} {road}" + (f" {carried(request)}" if files else ""))
        elif files and request.resource_type == "fetch":
            self._writes.append(f"GET {road}")

    def _stir(self, seconds: float) -> None:
        self._busy_until = max(self._busy_until, time.monotonic() + seconds)

    def _wait_still(self) -> None:
        """오가는 요청이 그치고, 새로 뜬 화면이면 틀까지 다 그려질 때까지 기다린다."""
        limit = time.monotonic() + STILL_LIMIT
        while time.monotonic() < min(self._busy_until, limit):
            self.page.wait_for_timeout(100)

    # 적기

    def snap(self, name: str, ms: int | None = None) -> None:
        """화면과, 그동안 보낸 차례 · 떴던 알림을 적는다. 그 뒤에 뒤로 미룬 일을 한다."""
        self.page.wait_for_timeout(LOOK.rest if ms is None else ms)
        self._wait_still()
        self.tab.snap(name, 0)
        self.tab.note("쓴 차례", *self._writes)
        self.tab.note("떴던 알림", *(words for words in self.page.evaluate(SAID) if "사이렌" not in words))
        self._writes = []
        self.page.evaluate("() => window.qaLate && window.qaLate()")
        self.page.wait_for_timeout(150)

    def note_pen(self) -> None:
        """펜으로 긋는 자리의 그림을 지문으로 적는다."""
        self.tab.note("펜 그림", *(f"{name} {print_of(base64.b64decode(url.partition(',')[2]))}" for name, url in self.page.evaluate(CANVASES)))

    # 열기 · 누르기

    def open(self, order: int, name: str = "", query: str = "", ms: int = 2200) -> None:
        """주문의 도면 상세를 연다."""
        self.page.goto(f"{self.tab.base}{BENCH}/{order}{query}", wait_until="load")
        self.snap(name or f"주문 {order}", ms)

    def click(self, target: str, nth: int = 0, name: str = "", ms: int | None = None) -> bool:
        """누르고 적는다."""
        if not self.tab.press(target, nth, ms=0):
            return False
        self.snap(name or f"누름 {target} [{nth}]", ms)
        return True

    def press(self, target: str, nth: int = 0, ms: int = 300) -> bool:
        """누르고 적지 않는다."""
        return self.tab.press(target, nth, ms=ms)

    def unfold(self, *words: str) -> None:
        """접힌 칸을 제목의 글로 찾아 편다."""
        for word in words:
            self.click(f'summary:has-text("{word}")', name=f"{word} 펴기", ms=500)

    def key(self, key: str, name: str = "", on: str = "", ms: int = 500) -> None:
        """글쇠를 누르고 적는다."""
        if on:
            self.page.locator(on).locator("visible=true").first.focus()
        self.page.keyboard.press(key)
        self.snap(name or f"글쇠 {key}", ms)

    def write(self, target: str, words: str, name: str = "", ms: int = 300) -> None:
        """칸에 글을 넣고 적는다."""
        box = self.tab.visible(target)
        if not box.count():
            self.tab.log.append(f"{MISSED}글 칸 {target} 없음")
            return
        box.first.fill(words)
        self.snap(name or f"글 {target}", ms)

    def pick(self, target: str, option: str, name: str = "", ms: int = 800) -> None:
        """펼침 목록에서 값으로 고르고 적는다."""
        box = self.tab.visible(target)
        if not box.count() or not box.first.locator(f'option[value="{option}"]').count():
            self.tab.log.append(f"{MISSED}{target} 에 {option} 없음")
            return
        box.first.select_option(value=option)
        self.snap(name or f"고름 {option}", ms)

    def _give(self, target: str, files: tuple[File, ...], dropped: bool, name: str, ms: int) -> None:
        if not self.page.locator(target).count():
            self.tab.log.append(f"{MISSED}파일 넣을 자리 {target} 없음")
            return
        self.page.evaluate(GIVE, [target, [(file, kind, base64.b64encode(body).decode()) for file, kind, body in files], dropped])
        self.snap(name, ms)

    def put(self, target: str, *files: File, name: str = "파일 고르기", ms: int = 1200) -> None:
        """파일 칸에 파일을 넣는다. 사람은 파일 고르는 창에서 고른다."""
        self._give(target, files, False, name, ms)

    def drop(self, target: str, *files: File, name: str = "끌어다 놓기", ms: int = 1200) -> None:
        """파일을 끌어다 놓는다."""
        self._give(target, files, True, name, ms)

    def shell_to(self, path: str, name: str, ms: int = 3000) -> None:
        """새로 읽지 않고 셸의 이음줄로 옮겨 간다. 창과 듣기가 남은 채 화면만 갈린다."""
        self.page.evaluate("() => { window.qaSame = true; }")
        if self.click(f'a[href="{path}"]:not([target]), a[href^="{path}?"]:not([target])', name=name, ms=ms):
            self.tab.note("문서를 새로 읽었나", "아니오" if self.page.evaluate("() => !!window.qaSame") else "예")

    def hold_answer(self, road: str) -> None:
        """주소에 `road` 가 든 요청의 답을 `let_go` 때까지 화면에 넘기지 않는다. 서버는 그대로 저장한다."""
        self.page.evaluate("""road => { const send = window.fetch.bind(window); const gate = new Promise(open => { window.qaLetGo = open; });
          window.fetch = async (...given) => { const said = await send(...given);
            if (String(given[0]?.url || given[0]).includes(road)) await gate; return said; }; }""", road)

    def let_go(self, name: str, ms: int = 4000) -> None:
        """잡아 둔 답을 넘기고, 그 뒤에 화면이 어떻게 되는지 적는다."""
        self.page.evaluate("() => window.qaLetGo()")
        self.snap(name, ms)
        self.tab.note("문서를 새로 읽었나", "아니오" if self.page.evaluate("() => !!window.qaSame") else "예")

    # 묻는 창

    def refuse(self) -> None:
        """다음에 뜨는 확인 창 하나는 [취소] 를 누른다."""
        self.page.evaluate("""() => { const ask = window.confirm;
          window.confirm = said => { window.confirm = ask; (window.qaAsked = window.qaAsked || []).push(said); return false; }; }""")

    def reply(self, words: str) -> None:
        """다음에 뜨는 글 묻는 창 하나에 이 글을 적는다."""
        self.page.evaluate("""words => { const ask = window.prompt;
          window.prompt = said => { window.prompt = ask; (window.qaAsked = window.qaAsked || []).push(said); return words; }; }""", words)

    def note_asked(self) -> None:
        """[취소] 를 누르거나 글을 적어 준 창의 글을 적는다."""
        self.tab.note("답해 준 물음", *self.page.evaluate("() => { const asked = window.qaAsked || []; window.qaAsked = []; return asked.length ? asked : ['없음']; }"))

    # 자료 마련하기

    def _quietly(self, what: str, act: Callable[[], Any]) -> None:
        """장면에 쓸 자료를 마련한다. 화면이 보낸 것이 아니므로 적지 않고, 되지 않았으면 그렇게 적는다."""
        status, said = act()
        self.tab.forget()
        self._writes = []
        if status >= 300:
            self.tab.log.append(f"{MISSED}{what} {status} {said[:200]}")

    def make(self, what: str, method: str, road: str, body: Any = None) -> None:
        """서버에 바로 시켜 자료를 마련한다."""
        self._quietly(what, lambda: self.page.evaluate(ASK, [method, road, body]))

    def edit_order(self, order: int, *, second_day: str = "", first_item: dict[str, Any] | None = None) -> None:
        """주문의 제품을 고친다. `second_day` 는 둘째 제품부터의 시공일, `first_item` 은 첫 제품에 덮어쓸 값."""
        self._quietly("주문 고치기", lambda: self.page.evaluate(EDIT_ORDER, [order, second_day, first_item]))

    def attach(self, order: int, file: File, **fields: str) -> None:
        """주문에 첨부 파일을 올려 둔다."""
        name, kind, body = file
        self._quietly("첨부 올리기", lambda: self.page.evaluate(
            SEND_FILE, [f"/api/orders/{order}/attachments", name, kind, base64.b64encode(body).decode(), fields]))
