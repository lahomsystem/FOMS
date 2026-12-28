"""화면에서 하는 일(누르기 · 글쇠 · 글 넣기 · 고르기 · 창 크기 · 다른 화면 열기)을 한 걸음씩 값으로 적고, 적은 대로 해 본다.

    STEPS = (click("[data-tab=week]"), key("Escape"), fill("[data-search]", "시험손님"), go("/admin/security-logs"))
    for step in STEPS:
        why = perform(page, step)     # 했으면 빈 글, 못 했으면 까닭

`area_profiles.py` 의 표가 구역마다 누를 곳을 이 값으로 적어 두고, 나란히 찍기 · 스위치 순간 · 스테이징 견주기가 함께 쓴다.
"""
from __future__ import annotations

import re
from contextlib import suppress
from dataclasses import dataclass
from typing import Any
from urllib.parse import urljoin

from tools.qa.same_styles import press

#: 화면이 뜬 뒤 자료를 마저 받기를 기다리는 시간. 늘 이어진 연결이 있으면 요청이 끝없이 남으므로 여기까지만 기다린다.
QUIET_LIMIT_MS = 5_000


@dataclass(frozen=True)
class Step:
    """한 걸음. `nth` 는 보이는 것 가운데 몇째인지, `value` 는 넣거나 고를 값."""

    action: str
    target: str = ""
    nth: int = 0
    value: str = ""

    @property
    def name(self) -> str:
        """기록에 적을 이름. 넣는 글은 손님 이름일 수 있어 적지 않는다."""
        if self.action == "key":
            return f"글쇠 {self.value}"
        if self.action == "narrow":
            return f"창 폭 {int(self.value):+}"
        if self.action == "go":
            return f"열기 {without_values(self.target)}"
        return f"{ACTIONS[self.action]} {self.target} [{self.nth}]"


ACTIONS = {"click": "누름", "fill": "글 넣음", "pick": "고름"}


def without_values(address: str) -> str:
    """주소에서 물음표 뒤의 값을 가린다."""
    path, mark, query = address.partition("?")
    named = (part.partition("=") for part in query.split("&")) if mark else ()
    return path + mark + "&".join(f"{name}=…" if equals else "…" for name, equals, _ in named)


def click(target: str, nth: int = 0) -> Step:
    return Step("click", target, nth)


def key(name: str) -> Step:
    return Step("key", value=name)


def fill(target: str, text: str) -> Step:
    """글을 넣고 Enter 를 누른다."""
    return Step("fill", target, value=text)


def pick(target: str, index: int) -> Step:
    """펼침 목록에서 몇째 것을 고른다."""
    return Step("pick", target, value=str(index))


def narrow(pixels: int) -> Step:
    """창 폭을 그만큼 바꾼다(줄일 때는 음수)."""
    return Step("narrow", value=str(pixels))


def go(address: str) -> Step:
    """지금 화면의 서버에서 다른 주소(`/admin/security-logs`)를 연다. 화면이 여럿인 구역에서 옮겨 다닐 때 쓴다."""
    return Step("go", address)


def open_address(page: Any, address: str) -> str:
    """지금 화면의 서버에서 그 주소를 열고 다 뜰 때까지 기다린다. 열렸으면 빈 글, 거절되거나 못 떴으면 까닭을 돌려준다."""
    from playwright.sync_api import Error, TimeoutError as PlaywrightTimeoutError

    try:
        answer = page.goto(urljoin(page.url, address), wait_until="load")
    except Error as err:
        found = re.search(r"net::\w+|Timeout \w+", str(err))
        return f"뜨지 않음({found[0] if found else type(err).__name__})"
    with suppress(PlaywrightTimeoutError):
        page.wait_for_load_state("networkidle", timeout=QUIET_LIMIT_MS)
    return f"거절됨({answer.status})" if answer and answer.status >= 400 else ""


def press_nth(page: Any, target: str, nth: int = 0) -> str:
    """보이는 것 가운데 `nth` 째를 누른다. 눌렀으면 빈 글, 못 눌렀으면 까닭을 돌려준다."""
    one = f"{target} >> visible=true >> nth={nth}"
    return press(page, one).replace(one, f"{target} [{nth}]")


def perform(page: Any, step: Step) -> str:
    """한 걸음을 한다. 했으면 빈 글, 못 했으면 까닭을 돌려준다."""
    if step.action == "key":
        page.keyboard.press(step.value)
        return ""
    if step.action == "narrow":
        size = page.viewport_size
        page.set_viewport_size({**size, "width": size["width"] + int(step.value)})
        return ""
    if step.action == "go":
        why = open_address(page, step.target)
        return why and f"{step.name} {why}"
    if step.action == "click":
        return press_nth(page, step.target, step.nth)
    box = page.locator(step.target).locator("visible=true")
    if box.count() <= step.nth:
        return f"{step.target} 없음"
    if step.action == "fill":
        box.nth(step.nth).fill(step.value)
        box.nth(step.nth).press("Enter")
        return ""
    if box.nth(step.nth).locator("option").count() <= int(step.value):
        return f"{step.target} 고를 것이 모자람"
    box.nth(step.nth).select_option(index=int(step.value))
    return ""
