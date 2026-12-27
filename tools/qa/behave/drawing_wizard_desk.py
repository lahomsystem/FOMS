"""도면 마법사를 눌러 보는 손. 그림판의 자리를 짚고 끄는 일과, 화면 글로는 보이지 않는 것을 적는 일을 맡는다.

그림판에 그린 것은 요소가 아니라 그림이라 화면을 옮겨 적은 줄에 나오지 않는다. 그래서 장면마다 시트에 든 값 · 고른 것 ·
그림판 그림의 지문을 함께 적는다. 저장 요청의 본문은 보낸 글자 그대로 적으므로 칸의 차례가 달라도 드러난다.
장면은 `drawing_wizard.py` 와 `drawing_wizard_*.py` 에 있다. 도면 마법사의 옛 코드를 지울 때 함께 지운다.
"""
from __future__ import annotations

import base64
import datetime
import hashlib
import re
import struct
from pathlib import Path
from typing import Any, Callable
from urllib.parse import unquote

from tools.qa.behave.tab import MISSED, Tab

#: 준비물의 주문 번호(심는 차례). 10 은 도면을 아직 안 그린 주문, 27~30 은 완료한 주문의 AS 도면이다.
NEVER_DRAWN, AS_ASKED, AS_DONE, OLD_FORM, NEW_FORM, DRAFTS, SENT, IN_FACTORY = 10, 27, 30, 31, 32, 33, 34, 43
#: 자동 저장이 도는 간격. 화면 코드가 이 간격으로 걸어 둔 일만 붙잡아 두었다가 장면이 시킬 때 한다.
AUTOSAVE_MS = 45_000

#: 문서가 뜨기 전에 넣는 글. 시간에 기대어 달라지던 것을 멈춘다.
#: - 무작위 번호는 늘 같은 차례로 나온다. 도면 코드가 뽑는 것과 다른 코드가 뽑는 것, 다시 그릴 때마다 빈자리를 재느라 뽑는 것을 따로
#:   센다. 느린 화면을 재는 표본은 뽑히지 않는다.
#: - 자동 저장은 장면이 시킬 때 하고, 비상 백업은 고치자마자 한다.
#: - 떠 있는 알림은 그 장면을 적은 뒤에 진다. 시트를 되살리는 띠는 그대로 둔다.
#: - 한꺼번에 올린 그림은 한 장씩 차례로 올라간다. 놓이는 차례가 먼저 온 답을 따르기 때문이다.
#: - 전달과 도면방 보내기는 앞의 요청과 대기함 그림을 다 받은 뒤에 보낸다. 전달하면 그 그림이 치워져 받던 그림이 없다고 나온다.
#: - 폴더를 고르는 창이 없는 브라우저로 만들어, 내보낸 파일을 내려받게 한다.
#: 새 화면이 칸 배치일 때 통째로 숨겨 두는 종류 딱지는 자리를 재지 않은 것으로 되돌린다. 숨기 전에 재었는지가 그때그때 다르고 화면에는
#: 보이지 않는다. 보이는 딱지의 자리는 그대로 적는다.
STEADY = r"""(() => {
  const seeds = {drawing: 20261216, measure: 20261216, other: 20261217};
  Math.random = () => { const road = new Error().stack, from = road.split('\n')[2] || ''; if (/rum-/.test(from)) return 0.99;
    const who = /partFreshPlan|partBasePlan/.test(road) ? 'measure' : /\/drawing\//.test(from) ? 'drawing' : 'other';
    const seed = seeds[who] = (seeds[who] + 0x6D2B79F5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  const every = window.setInterval.bind(window);
  window.qaTicks = [];
  window.setInterval = (work, ms, ...rest) => { if (ms !== AUTOSAVE_MS) return every(work, ms, ...rest); window.qaTicks.push(work); return -window.qaTicks.length; };
  const soon = window.setTimeout.bind(window), drop = window.clearTimeout.bind(window), late = new Map();
  window.setTimeout = (work, ms, ...rest) => {
    if (ms === 2000) return soon(work, 50, ...rest);
    if (!(ms >= 4000 && ms <= 12000) || ms === 6000) return soon(work, ms, ...rest);
    const id = -1 - ++window.qaLateCount; late.set(id, [work, ms]); return id;
  };
  window.qaLateCount = 0;
  window.clearTimeout = id => (late.delete(id) ? undefined : drop(id));
  window.qaLate = () => { for (const [id, [work, ms]] of [...late]) if (ms < 10000) { late.delete(id); work(); } };
  const send = window.fetch.bind(window);
  let line = Promise.resolve(), busy = 0;
  const count = going => { busy += 1; going.catch(() => 0).then(() => soon(() => { busy -= 1; }, 100)); return going; };
  const calm = async () => { for (let nth = 0, still = 0; nth < 40 && still < 3; nth++) { await new Promise(next => soon(next, 150));
    const seen = [...document.querySelectorAll('.dws-pending-thumb')]; seen.forEach(one => { one.loading = 'eager'; });
    still = !busy && seen.every(one => one.complete) ? still + 1 : 0; } };
  window.fetch = (road, ...rest) => {
    const to = String(road && road.url || road);
    if (/\/(transfer-drawing|push-manual)$/.test(to)) return calm().then(() => count(send(road, ...rest)));
    if (!/drawing-wizard\/(asset|import-attachment)$/.test(to)) return count(send(road, ...rest));
    const mine = line.then(() => send(road, ...rest));
    line = mine.catch(() => 0).then(() => new Promise(next => soon(next, 150)));
    return mine;
  };
  every(() => document.querySelectorAll('.dws-v2-auto .dws-pbadge').forEach(one => { if (one.offsetParent) return;
    one.removeAttribute('style'); one.classList.remove('dws-pbadge-sel', 'dws-pbadge-dim'); one._fw = 0; one._sel = false; one._r = null; }), 100);
  delete window.showDirectoryPicker;
})();""".replace("AUTOSAVE_MS", str(AUTOSAVE_MS))

#: 적은 장면에 떠 있던 알림을 지운다.
LATE = "() => window.qaLate && window.qaLate()"

#: 그림판에 든 것. 시트는 화면이 들고 있는 값을 칸의 차례까지 그대로 글로 바꾼다.
HELD = """() => {
  const core = window.FomsWizardCore;
  if (!core || !document.querySelector('#dws-anno canvas')) return null;
  const picked = core.stage().find('Transformer').flatMap(one => one.nodes()).map(node => node.id() || node.getAttr('annoId') || node.name());
  return {sheets: core.state().sheets.map(sheet => JSON.stringify(sheet)), at: core.index(), picked, one: core.selectedId(), dirty: core.isDirty(),
          zoom: core.zoom(), scroll: [document.getElementById('dws-canvas').scrollLeft, document.getElementById('dws-canvas').scrollTop].map(Math.round),
          pictures: [...document.querySelectorAll('#dws-anno canvas')].map(canvas => [canvas.width, canvas.height, canvas.toDataURL()])};
}"""
#: 그림판의 자리(시트 좌표)를 화면의 자리로. 보이지 않는 자리면 먼저 굴린다.
SPOT = """([x, y]) => {
  const board = document.getElementById('dws-anno'), view = document.getElementById('dws-canvas');
  const where = () => { const r = board.getBoundingClientRect(), k = r.width / window.FomsWizardCore.stageW; return [r.left + x * k, r.top + y * k]; };
  let [px, py] = where();
  const v = view.getBoundingClientRect();
  if (px < v.left + 8 || px > v.right - 24) view.scrollLeft += px - (v.left + v.width / 2);
  if (py < v.top + 8 || py > v.bottom - 24) view.scrollTop += py - (v.top + v.height / 2);
  return where();
}"""
#: 전달 대기함에 든 그림을 받아 내용의 지문과 크기를 낸다.
WAITING = """async order => {
  const said = await (await fetch(`/api/orders/${order}/drawing-wizard/pending`)).json();
  const out = [];
  for (const one of (said.data && said.data.pending) || []) {
    const got = await fetch(`/api/orders/${order}/drawing-wizard/asset-raw?key=${encodeURIComponent(one.key)}`);
    const bytes = new Uint8Array(await got.arrayBuffer());
    let text = ''; for (const b of bytes) text += String.fromCharCode(b);
    out.push([JSON.stringify(one), got.status, btoa(text)]);
  }
  return out;
}"""
#: 그림을 실어 보내는 요청의 칸 하나(이름 · 파일 이름 · 내용).
PART = re.compile(rb'name="(\w+)"(?:; filename="([^"]*)")?[^\r]*\r\n(?:Content-Type: [^\r]*\r\n)?\r\n(.*?)\r\n--', re.DOTALL)
#: 본문이 그림인 요청과 그림판이 받는 그림. 도구의 요청 줄에서는 빼고 여기서 크기와 지문으로 적는다.
PICTURE_ROADS = ("/drawing-wizard/sheet-png", "/drawing-wizard/asset")
DROP = """([target, x, y, files]) => {
  const bag = new DataTransfer();
  for (const [name, type, body] of files) bag.items.add(new File([Uint8Array.from(atob(body), c => c.charCodeAt(0))], name, {type}));
  const zone = document.querySelector(target);
  for (const kind of ['dragenter', 'dragover', 'drop'])
    zone.dispatchEvent(new DragEvent(kind, {bubbles: true, cancelable: true, dataTransfer: bag, clientX: x, clientY: y}));
}"""


def print_of(data: bytes) -> str:
    """그림 파일의 크기와 내용의 지문. 지문은 도구가 무작위 번호로 보고 지우지 않게 짧게 자른다."""
    size = "x".join(str(n) for n in struct.unpack(">II", data[16:24])) if data[:4] == b"\x89PNG" else f"{len(data)}바이트"
    return f"{size} {hashlib.sha256(data).hexdigest()[:20]}"


def uploaded(request: Any) -> str:
    """그림을 실어 보낸 요청 한 줄. 칸은 보낸 차례대로, 그림은 크기와 지문으로 적는다."""
    parts = PART.findall(request.post_data_buffer or b"")
    return " ".join(f"{name.decode()}={file.decode() + ' ' + print_of(body) if file else body.decode()}" for name, file, body in parts) or "본문 없음"


def on_both(*acts: Callable[[Tab, str], None]) -> list[Callable[[Tab], None]]:
    """장면마다 예전 화면(v1)에서 하는 것과 새 화면(v2)에서 하는 것을 하나씩 만든다. 이름 끝에 갈래가 붙는다."""
    def on(act: Callable[[Tab, str], None], ui: str) -> Callable[[Tab], None]:
        def run(tab: Tab) -> None:
            act(tab, ui)

        run.__name__ = f"{act.__name__}_{ui}"
        return run

    return [on(act, ui) for act in acts for ui in ("v1", "v2")]


class Desk:
    """마법사를 연 탭 하나."""

    def __init__(self, tab: Tab, order: int, ui: str = "") -> None:
        """Args:
            tab: 누르고 적는 탭.
            order: 주문 번호.
            ui: 화면 갈래(v1 · v2). 비우면 주소에 적지 않아 기억해 둔 화면이 뜬다.
        """
        self.tab, self.order = tab, order
        self.path = f"/erp/drawing-workbench/{order}/wizard" + (f"?ui={ui}" if ui else "")
        self.now = datetime.datetime.fromisoformat(tab.clock)
        self._writes: list[str] = []
        self._drawn: list[str] = []
        tab.context.add_init_script(STEADY)
        tab.page.on("request", self._note_request)

    def _note_request(self, request: Any) -> None:
        """저장 요청은 나간 차례를, 그림은 내용의 지문을 모은다."""
        road = request.url.removeprefix(self.tab.base)
        if road.startswith(("http", "blob:", "data:")):
            return
        if request.method != "GET":
            picture = any(part in road for part in PICTURE_ROADS)
            self._writes.append(f"{request.method} {road}" + (f" {uploaded(request)}" if picture else ""))
        elif PICTURE_ROADS[1] in road:
            self._drawn.append(unquote(road))

    @property
    def page(self) -> Any:
        return self.tab.page

    # 적기

    def snap(self, name: str, ms: int | None = None) -> None:
        """화면과 그림판을 함께 적는다."""
        self.tab.snap(name, ms)
        self.note_board()
        self.page.evaluate(LATE)

    def _note_roads(self) -> None:
        """모아 둔 저장 요청과 받은 그림을 적는다. 같은 그림은 한 번만 적는다."""
        self.tab.note("쓴 차례", *self._writes)
        self.tab.note("받은 그림", *sorted(set(self._drawn)))
        self._writes, self._drawn = [], []

    def note_board(self) -> None:
        """그림판에 든 값과 그림을 바로 앞 장면에 붙여 적는다."""
        self._note_roads()
        held = self.page.evaluate(HELD)
        if not held:
            self.tab.note("그림판", "없음")
            return
        pictures = held.pop("pictures")
        self.tab.note("시트", *held.pop("sheets"))
        self.tab.note("그림판", held, *(f"그림 {w}x{h} {print_of(base64.b64decode(url.partition(',')[2]))}" for w, h, url in pictures))

    def note_waiting(self) -> None:
        """전달 대기함에 든 줄과 그림을 적는다. 저장이 만든 그림이 같은지는 이것으로 본다."""
        rows = self.page.evaluate(WAITING, self.order)
        self.tab.forget()  # 견주려고 받은 것은 화면이 보낸 것이 아니다
        self._drawn = []
        self.tab.note("대기함", len(rows), *(f"{row} {status} {print_of(base64.b64decode(body))}" for row, status, body in rows))

    # 열기 · 누르기

    def open(self, name: str = "열기", ms: int = 3500) -> None:
        """마법사를 열고 시트와 그림이 다 뜬 뒤에 적는다."""
        self.page.goto(self.tab.base + self.path, wait_until="load")
        self.snap(name, ms)

    def later(self, seconds: float = 1) -> None:
        """멈춘 시계를 조금 앞으로 옮긴다. 방금 연 글 칸을 지키는 시간이나 이어 누른 글쇠를 묶는 시간이 지나야 다음 일이 된다."""
        self.now += datetime.timedelta(seconds=seconds)
        self.page.clock.set_fixed_time(self.now)

    def click(self, target: str, nth: int = 0, name: str = "", ms: int | None = None) -> bool:
        """단추를 누르고 적는다."""
        self.later()
        done = self.tab.click(target, nth, name=name, ms=ms)
        if done:
            self.note_board()
            self.page.evaluate(LATE)
        return done

    def press(self, target: str, nth: int = 0, ms: int = 200) -> bool:
        """단추를 누르고 적지 않는다."""
        self.later()
        return self.tab.press(target, nth, ms=ms)

    def menu(self, button: str, name: str = "", ms: int = 900) -> None:
        """앱바의 단추를 누르고 적는다. 새 화면은 같은 일을 하는 단추가 ⋯ 메뉴 안에 있다."""
        if self.tab.visible(f"#{button}").count():
            self.click(f"#{button}", name=name, ms=ms)
            return
        self.press("#dws-v2-more")
        self.click(f'#dws-v2-more-menu [data-v2-for="{button}"]', name=name, ms=ms)

    def pick(self, target: str, option: str | int, name: str = "", ms: int = 900) -> None:
        """펼침 목록에서 고르고 적는다."""
        self.later()
        if self.tab.pick(target, option, name, ms):
            self.note_board()
            self.page.evaluate(LATE)

    def keys(self, *keys: str, name: str = "", ms: int = 500) -> None:
        """글쇠를 차례로 누르고 적는다."""
        for key in keys:
            self.later()
            self.page.keyboard.press(key)
        self.snap(name or "글쇠 " + " ".join(keys), ms)

    # 그림판

    def spot(self, x: float, y: float) -> tuple[float, float]:
        """시트의 자리가 화면의 어디인지."""
        self.page.evaluate(SPOT, [x, y])
        left, top = self.page.evaluate(SPOT, [x, y])
        return left, top

    def touch(self, x: float, y: float, name: str, *, hold: str = "", twice: bool = False, ms: int = 500) -> None:
        """그림판의 자리를 누르고 적는다. `hold` 는 누르는 동안 잡고 있을 글쇠."""
        self.later()
        if hold:
            self.page.keyboard.down(hold)
        self.page.mouse.click(*self.spot(x, y), click_count=1, delay=20)
        if twice:
            self.page.mouse.click(*self.spot(x, y), click_count=2, delay=20)
        if hold:
            self.page.keyboard.up(hold)
        self.snap(name, ms)

    def drag(self, *points: tuple[float, float], name: str, hold: str = "", ms: int = 600) -> None:
        """그림판의 자리를 이어 끌고 적는다."""
        self.later()
        places = [self.spot(*points[0])]
        left, top = places[0]
        scale = self.page.evaluate("document.getElementById('dws-anno').getBoundingClientRect().width / window.FomsWizardCore.stageW")
        places += [(left + (x - points[0][0]) * scale, top + (y - points[0][1]) * scale) for x, y in points[1:]]
        self.page.mouse.move(*places[0])
        if hold:
            self.page.keyboard.down(hold)
        self.page.mouse.down()
        for place in places[1:]:
            self.page.mouse.move(*place, steps=5)
        self.page.mouse.up()
        if hold:
            self.page.keyboard.up(hold)
        self.snap(name, ms)

    def middle(self, kind: str, nth: int = 0) -> tuple[float, float]:
        """지금 시트에 놓인 것 가운데 `kind` 의 몇째(끝에서부터는 음수)가 있는 자리의 한가운데."""
        held = self.page.evaluate("""kind => { const core = window.FomsWizardCore;
          return core.state().sheets[core.index()].objects.filter(one => one.type === kind).map(one => [one.x + (one.w || 0) / 2, one.y + (one.h || 20) / 2]); }""", kind)
        return tuple(held[nth])

    # 글 · 그림

    def write_cell(self, key: str, text: str, name: str = "") -> None:
        """표의 칸을 비우고 글을 넣는다."""
        cell = self.tab.visible(f'#dws-form [data-dws-form-key="{key}"]').first
        if not cell.count():
            self.tab.log.append(f"{MISSED}표 칸 {key} 없음")
            return
        self.later()
        cell.focus()
        self.page.keyboard.press("Control+a")
        self.page.keyboard.insert_text(text)
        cell.blur()
        self.snap(name or f"칸 {key}", 400)

    def upload(self, *files: tuple[str, bytes], name: str, ms: int = 4000) -> None:
        """[이미지] 단추의 파일 칸으로 그림을 올린다."""
        self.later()
        self.page.locator("#dws-file-input").set_input_files([{"name": file, "mimeType": "image/png", "buffer": body} for file, body in files])
        self.snap(name, ms)

    def drop(self, *files: tuple[str, bytes], name: str, at: tuple[float, float] = (900, 500), target: str = "#dws-stage", ms: int = 4000) -> None:
        """그림 파일을 끌어다 놓는다."""
        self.later()
        self.page.evaluate(DROP, [target, *self.spot(*at), [(file, "image/png", base64.b64encode(body).decode()) for file, body in files]])
        self.snap(name, ms)

    # 저장

    def save_with(self, *, send: bool, push: bool = False, name: str = "저장", ms: int = 6000) -> None:
        """[저장] 창에서 같이 할 일을 고르고 누른다."""
        self.press("#dws-btn-save")
        for what, wanted in (("send", send), ("push", push)):
            box = self.page.locator(f'[data-savesend="{what}"]')
            if box.is_checked() != wanted and box.is_enabled():
                box.click()
        self.snap(f"{name} 창", 300)
        self.click("[data-savesend-go]", name=name, ms=ms)
        self.note_waiting()

    def autosave(self, name: str = "자동 저장", ms: int = 2000) -> None:
        """자동 저장이 돌 때가 된 것으로 하고 적는다. 걸어 둔 일이 하나가 아니면 그렇게 적는다."""
        self.later(AUTOSAVE_MS / 1000)
        count = self.page.evaluate("() => { window.qaTicks.forEach(work => work()); return window.qaTicks.length; }")
        self.snap(name, ms)
        self.tab.note("자동 저장에 걸린 일", count)

    def refuse(self) -> None:
        """다음에 뜨는 확인 창 하나는 [취소] 를 누른다."""
        self.page.evaluate("""() => { const ask = window.confirm;
          window.confirm = said => { window.confirm = ask; (window.qaAsked = window.qaAsked || []).push(said); return false; }; }""")

    def reply(self, words: str) -> None:
        """다음에 뜨는 글 묻는 창 하나에 이 글을 적는다. 무엇을 물었는지도 남긴다."""
        self.page.evaluate("""words => { const ask = window.prompt;
          window.prompt = said => { window.prompt = ask; (window.qaAsked = window.qaAsked || []).push(said); return words; }; }""", words)

    def note_asked(self) -> None:
        """[취소] 를 누르거나 글을 적어 준 창의 글을 적는다."""
        self.tab.note("답해 준 물음", *self.page.evaluate("() => { const asked = window.qaAsked || []; window.qaAsked = []; return asked.length ? asked : ['없음']; }"))

    def got_file(self, target: str, name: str, ms: int = 15_000) -> None:
        """누르고, 받은 그림 파일의 이름과 내용의 지문을 적는다."""
        from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

        try:
            with self.page.expect_download(timeout=ms) as coming:
                self.press(target, ms=0)
            got = f"{coming.value.suggested_filename} {print_of(Path(coming.value.path()).read_bytes())}"
        except PlaywrightTimeoutError:
            got = "받은 파일 없음"
        self.snap(name, 1500)
        self.tab.note("받은 파일", got)
