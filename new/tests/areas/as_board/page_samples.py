"""AS 화면 시험이 함께 쓰는 도구. 같은 주소를 옛 코드와 새 코드에 보내고, 나온 것을 견줄 수 있는 꼴로 담는다."""

from __future__ import annotations

import copy
import re
from dataclasses import dataclass, field
from typing import Any

import pytest
from flask import template_rendered

from db import engine
from foms.areas.as_board.routes import page as new_page, panels as new_panels
from models import Order, User
from tests.areas.as_board.list_samples import sql_of
from tests.areas.as_board.test_screens_same import NEW_NAMES

#: 요청마다 새로 만들어지는 물건이라 견줄 뜻이 없는 값. ``brands`` 는 새 템플릿만 받는다.
NOT_COMPARED = {"g", "request", "session", "brands"}
#: 걸린 시간이나 크기를 적는 머리글. 숫자는 돌릴 때마다 다르니 빼고 견준다. 잰 단계의 이름은 남는다.
COUNTED = ("X-FOMS-EPT-B7", "Server-Timing", "Content-Length")
#: 요청마다 새로 짓거나 느릴 때만 덧붙는 값이라 있는지만 견주는 머리글.
FRESH = ("X-Request-ID", "X-FOMS-REQ-DIAG", "Set-Cookie", "ETag")


@dataclass
class Seen:
    """요청 하나에서 나온 것."""

    status: int = 0
    move_to: str | None = None
    headers: list = field(default_factory=list)
    drawn: list = field(default_factory=list)
    sql: list = field(default_factory=list)
    new_code_ran: int = 0


def _plain(value: Any) -> Any:
    """주문은 칸 값과 덧붙인 표시 값으로 풀고, 나머지는 그 순간의 값으로 베낀다."""
    if isinstance(value, Order):
        return {name: _plain(inner) for name, inner in vars(value).items() if name != "_sa_instance_state"}
    if isinstance(value, User):
        return value.id
    if isinstance(value, dict):
        return {key: _plain(inner) for key, inner in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(inner) for inner in value]
    if callable(value):
        return getattr(value, "__name__", type(value).__name__)
    return copy.copy(value)


def _steady(name: str, value: str) -> str:
    """머리글 값에서 돌릴 때마다 달라지는 것을 뺀다."""
    if name in FRESH:
        return ""
    return re.sub(r"[\d.]+", "", value) if name.startswith(COUNTED) else value


@pytest.fixture
def ask_both(app, client, monkeypatch):
    """``ask_both(주소)`` 는 (옛 코드에서 나온 것, 새 코드에서 나온 것)을 준다. foms_shell 이 있으면 조각으로 부른다."""
    ran: list[str] = []
    for module, name in ((new_page, "read_page_ask"), (new_panels, "find_board_order")):
        real = getattr(module, name)
        monkeypatch.setattr(module, name, lambda *args, real=real, name=name: ran.append(name) or real(*args))

    def ask(address: str, areas: str) -> Seen:
        monkeypatch.setenv("FOMS_NEW_AREAS", areas)
        ran.clear()
        seen = Seen()
        shell = {"X-FOMS-ERP-SHELL": "1"} if "foms_shell" in address else {}

        def note(_sender: Any, template: Any, context: dict, **_more: Any) -> None:
            values = {key: _plain(value) for key, value in context.items() if key not in NOT_COMPARED}
            seen.drawn.append((NEW_NAMES.get(template.name, template.name) if not areas else template.name, values))

        with template_rendered.connected_to(note, app):
            answer, sent = sql_of(engine, lambda: client.get(address, headers=shell))
        seen.status, seen.move_to, seen.new_code_ran = answer.status_code, answer.headers.get("Location"), len(ran)
        seen.headers = [(name, _steady(name, value)) for name, value in answer.headers]
        seen.sql = [(text, repr(values)) for text, values in sent]
        return seen

    def both(address: str) -> tuple[Seen, Seen]:
        ask(address, "")  # 메뉴처럼 잠깐 기억해 두는 값을 먼저 채운다. 그래야 두 쪽이 같은 자리에서 시작한다
        return ask(address, ""), ask(address, "as_board")

    return both


def check_same(old: Seen, new: Seen) -> None:
    """새 코드가 정말 돌았고, 상태 · 머리글 · SQL · 템플릿에 넘긴 값이 모두 같은지 본다."""
    assert (old.new_code_ran, new.new_code_ran) == (0, 1), "옛 코드와 새 코드가 한 번씩 답해야 합니다"
    assert (new.status, new.move_to) == (old.status, old.move_to)
    assert new.headers == old.headers, sorted(set(new.headers) ^ set(old.headers))
    assert new.sql == old.sql, [pair for pair in zip(old.sql, new.sql) if pair[0] != pair[1]][:1]
    assert [name for name, _values in new.drawn] == [name for name, _values in old.drawn]
    for (_name, after), (_same, before) in zip(new.drawn, old.drawn):
        assert set(after) == set(before)
        assert after == before, [name for name in before if after[name] != before[name]]
