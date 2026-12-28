"""누르고 적는 탭. 한 가지 일을 할 때마다 화면에 남은 것 · 서버로 보낸 것 · 오류를 줄글로 옮겨 적는다.

    def pc_search(tab):                          # 구역마다 이런 함수를 만들고 RUNS 에 적는다
        tab.go("/erp/completion")
        tab.click("[data-tab=week]")
        tab.key("Escape")
    RUNS = [Run("admin", "pc", pc_search)]

`tools/qa/same_actions.py` 가 옛 화면과 새 화면에서 같은 함수를 돌려 두 기록을 줄마다 견준다.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from fnmatch import fnmatch
from pathlib import Path
from typing import Any, Callable, Iterable

from tools.qa.before_after import clean
from tools.qa.fixture_browser import still_page
from tools.qa.page_steps import Step, perform, press_nth
from tools.qa.page_text import Screen, read, shows
from tools.qa.same_styles import MEASURING

#: 화면 코드와 상관없이 브라우저와 셸이 하는 말.
CHATTER = re.compile("NO_BUFFER_SPACE|ERR_FAILED|preload|AudioContext|Service Worker|Socket.IO")
TOASTS = "() => [...document.querySelectorAll('[class*=toast]')].map(e => e.innerText.trim()).filter(Boolean)"
SCENE, MISSED = "### ", "!! "
#: `Look.headers` 를 켰을 때 적는 요청 머리글(보안 토큰은 이름에 csrf 가 든다).
SENT_HEADERS = ("accept", "content-type", "x-requested-with")
#: 폼에 숨겨 보내는 보안 토큰. 로그인할 때마다 다르다.
FORM_TOKEN = re.compile(r'(csrf_token(?:=|"\s+))[\w.%-]+')
#: 어느 화면에나 있는 틀(알림 종 · 위쪽 차림표의 배지)이 보내는 읽기. 화면의 요청과 때가 따로 논다.
LAYOUT_READS = ("/api/notices", "/api/notifications/", "/triage/pending-count")


@dataclass(frozen=True)
class Look:
    """한 구역에서 무엇을 적을지.

    Attributes:
        page: 견주는 화면의 주소.
        screen: 화면에서 옮겨 적을 것.
        quiet: 적지 않을 요청(주소에 든 글). 화면과 상관없이 제때 도는 알림 같은 것.
        headers: 요청의 머리글까지 적는다.
        rest: 누르거나 고른 뒤 적기 전에 기다리는 시간(밀리초). 답을 받아 다시 그리기까지 넉넉해야 한다.
    """

    page: str
    screen: Screen
    quiet: tuple[str, ...] = ()
    headers: bool = False
    rest: int = 700


@dataclass(frozen=True)
class Run:
    """한 계정이 한 크기에서 할 일."""

    who: str
    size: str
    act: Callable[["Tab"], None]

    @property
    def name(self) -> str:
        return f"{self.who} {self.size} {self.act.__name__}"

    def chosen(self, only: Iterable[str]) -> bool:
        """`only` 에 함수 이름이나 `계정-크기-함수` 가 있는지(* 는 아무 글). 비었으면 모두 한다."""
        names = self.act.__name__, self.name.replace(" ", "-")
        return not only or any(fnmatch(name, shape) for name in names for shape in only)


def request_line(request: Any, base: str) -> str:
    """보낸 요청 한 줄: 방법 · 주소 · 본문. 화면의 폼이 통째로 보낸 것도 칸마다 견줄 수 있게 본문까지 적는다."""
    body = FORM_TOKEN.sub(r"\1", clean((request.post_data_buffer or b"").decode("utf-8", "replace"), base))
    return f"{request.method} {clean(request.url, base)} {re.sub(r'-{4,}[A-Za-z]*Boundary[0-9A-Za-z]+', 'BOUND', body)}".rstrip()


def layout_last(sent: list[str]) -> list[str]:
    """화면이 보낸 것은 보낸 차례대로 두고, 틀이 보낸 읽기는 맨 뒤로 모아 차례를 없앤다. 수는 그대로다."""
    layout = [one for one in sent if one.startswith("GET ") and any(part in one for part in LAYOUT_READS)]
    return [one for one in sent if one not in layout] + sorted(layout)


def merged_reads(sent: list[str], part: str) -> list[str]:
    """보낸 것 가운데 주소에 `part` 가 든 읽기 요청(빈 글이면 모두)을 겹친 것끼리 합쳐 맨 뒤로 모은다. 저장 요청은 그대로 둔다."""
    reads = {one for one in sent if one.startswith("GET ") and part in one}
    return [one for one in sent if one not in reads] + sorted(reads)


def request_lines(sent: list[str], pictures: list[str], merge: str | None) -> list[str]:
    """그동안 보낸 것과 받은 그림을 적은 줄. `merge` 는 `Tab.snap` 에서 설명한다."""
    asked = layout_last(sent) if merge is None else merged_reads(layout_last(sent), merge)
    return [*(f"보냄 {one}" for one in asked), *(f"그림 {one}" for one in sorted(pictures) if merge != "")]


class Tab:
    """브라우저 탭 하나와 그 기록."""

    def __init__(self, context: Any, base: str, clock: str, look: Look) -> None:
        """Args:
            context: 로그인한 브라우저(`fixture_browser.open_context`).
            base: 서버 주소.
            clock: 화면의 시계를 멈춰 둘 시각.
            look: 어느 화면에서 무엇을 적을지.
        """
        self.context, self.base, self.clock, self.look = context, base, clock, look
        self.log: list[str] = []
        self.saw_area = False
        self._open()

    def _open(self) -> None:
        self.page = page = still_page(self.context, self.clock)
        self.forget()
        page.on("request", self._note_request)
        page.on("response", self._note_refusal)
        page.on("pageerror", lambda err: self._troubles.append(f"오류 {err}"))
        page.on("console", self._note_console)
        page.on("dialog", self._accept_dialog)

    def forget(self) -> None:
        """지금까지 모은 요청과 오류를 적지 않고 버린다."""
        self._sent: list[str] = []
        self._pictures: list[str] = []
        self._troubles: list[str] = []

    def _is_shell_piece(self, url: str) -> bool:
        """셸이 옮겨 갈 때를 대비해 틈틈이 받아 두는 화면 조각인지. 받는 때가 그때그때 다르다."""
        path = url.removeprefix(self.base)
        other_screen = path.startswith("/erp/") and not path.startswith(("/erp/api/", self.look.page))
        return other_screen or path == f"{self.look.page}?foms_shell=fragment"

    def _note_request(self, request: Any) -> None:
        url, kind = request.url, request.resource_type
        if not url.startswith(self.base) or any(part in url for part in ("/static/", *MEASURING, *self.look.quiet)):
            return
        if kind == "document":
            self._sent.append(f"문서 {request_line(request, self.base)}")
        elif kind == "image":
            self._pictures.append(clean(url, self.base))
        elif not self._is_shell_piece(url):
            self._sent.append(self._with_headers(request))

    def _with_headers(self, request: Any) -> str:
        line = request_line(request, self.base)
        if not self.look.headers:
            return line
        return line + " " + json.dumps({k: v for k, v in sorted(request.headers.items()) if k in SENT_HEADERS or "csrf" in k})

    def _note_refusal(self, response: Any) -> None:
        if response.status >= 400 and response.url.startswith(self.base) and not self._is_shell_piece(response.url):
            self._troubles.append(f"실패 {response.status} {clean(response.url, self.base)}")

    def _note_console(self, message: Any) -> None:
        spoken = message.type in ("error", "warning") and not CHATTER.search(message.text)
        if spoken and not self._is_shell_piece(message.location["url"]):
            self._troubles.append(f"콘솔 {message.type} {clean(message.text, self.base).splitlines()[0][:300]}")

    def _accept_dialog(self, dialog: Any) -> None:
        self._sent.append(f"알림 {dialog.type} {dialog.message}")
        dialog.accept()

    # 적기

    def note(self, name: str, *values: Any) -> None:
        """화면을 옮겨 적은 줄에는 없는 사실을 값마다 한 줄씩 적는다. 바로 앞 장면에 딸린 것이 된다."""
        self.log += [f"{name} {value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)}" for value in values]

    def snap(self, name: str, ms: int | None = None, merge: str | None = None) -> None:
        """기다렸다가 화면과, 그동안 보낸 것 · 오류를 적는다.

        Args:
            name: 장면 이름.
            ms: 기다릴 시간(밀리초). 주지 않으면 `Look.rest` 만큼.
            merge: 주소에 이 글이 든 읽기 요청(빈 글이면 모두)은 몇 번 어떤 차례로 보냈는지 보지 않는다. 몇 초마다 되묻거나
                화면이 바뀌는 때와 겹치는 요청은 같은 화면을 두 번 열어도 수와 차례가 달라진다. 빈 글이면 받은 그림도 적지
                않는다. 그리다 만 화면의 그림까지 받기 때문이다. 화면에 남은 그림의 주소는 화면을 옮겨 적은 줄에 있다.
        """
        self.page.wait_for_timeout(self.look.rest if ms is None else ms)
        toasts = self.page.evaluate(TOASTS)
        lines = read(self.page, self.look.screen, self.base)
        self.saw_area |= shows(lines)
        self.log += [SCENE + name, *lines, *(f"떠 있는 알림 {text}" for text in toasts),
                     *request_lines(self._sent, self._pictures, merge), *(f"기록 {one}" for one in sorted(self._troubles))]
        self.forget()

    # 하기

    def new_page(self, path: str, ready: Callable[["Tab"], Any] | None = None, ms: int = 1400) -> None:
        """새 탭에서 주소를 연다(적지 않는다). `ready` 는 열기 전에 할 일이다(가짜 답 걸어 두기)."""
        self.page.close()
        self._open()
        if ready:
            ready(self)
        self.page.goto(self.base + path, wait_until="load")
        self.page.wait_for_timeout(ms)

    def go(self, path: str, name: str = "처음") -> None:
        """이 탭에서 주소를 열고 적는다."""
        self.page.goto(self.base + path, wait_until="load")
        self.snap(name, 1300)

    def reload(self, name: str = "새로고침") -> None:
        self.page.reload(wait_until="load")
        self.snap(name, 1300)

    def press(self, target: str, nth: int = 0, ms: int | None = None) -> bool:
        """누르고 적지 않는다. 못 누르면 그 까닭을 적고 False."""
        why = press_nth(self.page, target, nth)
        if why:
            self.log.append(MISSED + clean(why, self.base))
            return False
        self.page.wait_for_timeout(self.look.rest if ms is None else ms)
        return True

    def click(self, target: str, nth: int = 0, name: str = "", ms: int | None = None) -> bool:
        """누르고 적는다. 못 누르면 그 까닭을 적고 False."""
        if not self.press(target, nth, ms=0):
            return False
        self.snap(name or f"누름 {target} [{nth}]", ms)
        return True

    def do(self, step: Step, ms: int | None = None) -> None:
        """한 걸음을 하고 적는다. 못 하면 그 까닭을 적는다."""
        why = perform(self.page, step)
        if why:
            self.log.append(MISSED + clean(why, self.base))
        else:
            self.snap(step.name, ms)

    def click_each(self, target: str, most: int, ms: int = 120) -> None:
        """목록의 줄을 처음부터 차례로 누르고 적는다."""
        for nth in range(min(most, self.page.locator(target).count())):
            self.click(target, nth, ms=ms)

    def key(self, key: str, name: str = "", ms: int | None = None, on: str = "") -> None:
        """글쇠를 누르고 적는다. `on` 을 주면 그 요소에 초점을 옮긴 뒤에 누른다."""
        if on:
            self.page.locator(on).first.focus()
        self.page.keyboard.press(key)
        self.snap(name or f"글쇠 {key} {on}".rstrip(), ms)

    def pick(self, target: str, option: str | int, name: str = "", ms: int = 900) -> bool:
        """펼침 목록에서 값(글)이나 몇째(수)로 고르고 적는다. 목록이 안 보이면 그 까닭을 적고 False."""
        box = self.visible(target)
        if not box.count():
            self.log.append(f"{MISSED}{target} 없음")
            return False
        box.first.select_option(**({"index": option} if isinstance(option, int) else {"value": option}))
        self.snap(name or f"고름 {target} {option}", ms)
        return True

    def back(self, name: str = "뒤로 가기", ms: int = 1300) -> None:
        self.page.evaluate("history.back()")
        self.snap(name, ms)

    def forward(self, name: str = "앞으로 가기", ms: int = 1300) -> None:
        self.page.evaluate("history.forward()")
        self.snap(name, ms)

    def resize(self, width: int, height: int, name: str, ms: int = 700) -> None:
        self.page.set_viewport_size({"width": width, "height": height})
        self.snap(name, ms)

    def download(self, target: str, name: str) -> None:
        """누르고, 받은 파일의 이름과 내용을 적는다. 2.5초 안에 받지 못하면 그렇게 적는다."""
        from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

        try:
            with self.page.expect_download(timeout=2500) as coming:
                self.press(target, ms=0)
            got = [coming.value.suggested_filename, Path(coming.value.path()).read_text(encoding="utf-8")]
        except PlaywrightTimeoutError:
            got = ["받은 파일 없음"]
        self.snap(name, 300)
        self.note("받은 파일", got)

    def visible(self, target: str) -> Any:
        """보이는 것만 추린 자리."""
        return self.page.locator(target).locator("visible=true")

    # 서버의 답 바꾸기

    def answer(self, pattern: str, status: int, body: str, content_type: str = "application/json") -> None:
        """이 주소에 정해 둔 답을 준다. 상태가 0 이면 연결을 끊는다."""
        self.page.route(pattern, lambda route: route.fulfill(status=status, body=body, content_type=content_type) if status else route.abort())

    def edit_answer(self, pattern: str, edit: Callable[[Any], Any]) -> None:
        """서버의 진짜 답(JSON)을 `edit` 로 고쳐서 준다."""
        def swap(route: Any) -> None:
            route.fulfill(status=200, content_type="application/json", body=json.dumps(edit(json.loads(route.fetch().text())), ensure_ascii=False))

        self.page.route(pattern, swap)

    def real_answer(self, pattern: str) -> None:
        """이 주소에 걸어 둔 답을 풀어 서버의 답이 오게 한다."""
        self.page.unroute(pattern)
