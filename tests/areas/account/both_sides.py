"""로그인 구역에 같은 요청을 옛 코드와 새 코드로 한 번씩 보내 견준다.

견주는 것: 답(상태 · 머리글 · 화면마다 싣는 줄을 뺀 글자) · 답을 받은 뒤의 세션 값 · SQL 문장과 값의 차례 · 커밋과 되감기 · 경고 글 · 끝난 뒤 모든 표의 내용.
"""

from __future__ import annotations

import os
from typing import Any, Callable, Iterator, NamedTuple

import pytest
from sqlalchemy import event
from werkzeug import security

from db import db_session
from foms.platform import area_switch
from foms.services import asset_urls
from foms.services.security import session_guard
from models import User
from tests.areas.account.screen_text import NEW_FILES, screen_lines
from tests.areas.ship_assign.both_ways import answer, first_differences, run_once

PASSWORD = "Abcdef12"
WRONG_PASSWORD = "Wrongpw99"
NEW_PASSWORD = "Newpass34"
_HASH = security.generate_password_hash(PASSWORD, method="pbkdf2:sha256:1")


class Seen(NamedTuple):
    """요청 하나를 보낸 뒤 밖에서 보이는 것."""

    status: int
    headers: dict[str, str]
    text: str
    session: list[tuple[str, Any]]

    @property
    def goes_to(self) -> str | None:
        """옮겨 가는 주소."""
        return self.headers.get("Location")

    @property
    def login(self) -> dict[str, Any]:
        """안내 글을 뺀 세션 값."""
        return {key: value for key, value in self.session if key != "_flashes"}

    @property
    def notices(self) -> list[tuple[str, str]]:
        """다음 화면에 뜰 (갈래, 글)."""
        return [tuple(pair) for pair in dict(self.session).get("_flashes", [])]


def add_user(username: str, **fields: Any) -> int:
    """비밀번호가 :data:`PASSWORD` 인 사람을 넣고 번호를 준다."""
    values = {"name": "홍길동", "role": "STAFF", "team": "CS", "is_active": True, "password": _HASH, **fields}
    user = User(username=username, **values)
    db_session.add(user)
    db_session.commit()
    return user.id


class Visitor:
    """브라우저 하나. 보낸 요청마다 답과 세션을 적어 둔다."""

    def __init__(self, app: Any) -> None:
        self._app = app
        self._client = app.test_client()
        self.seen: list[Seen] = []

    def another_browser(self) -> None:
        """쿠키가 없는 새 브라우저로 바꾼다."""
        self._client = self._app.test_client()

    def put_session(self, **values: Any) -> None:
        """세션 값을 손으로 적는다."""
        with self._client.session_transaction() as login:
            login.update(values)

    def get(self, path: str, **options: Any) -> Seen:
        """화면을 연다."""
        return self._note(self._client.get(path, **options))

    def post(self, path: str, headers: dict[str, str] | None = None, **form: str) -> Seen:
        """폼을 보낸다."""
        return self._note(self._client.post(path, data=form, headers=headers))

    def sign_in(self, username: str, password: str = PASSWORD, **form: str) -> Seen:
        """로그인 화면에서 아이디와 비밀번호를 보낸다."""
        return self.post("/login", username=username, password=password, **form)

    def _note(self, response: Any) -> Seen:
        status, headers, text = answer(response)
        headers = [pair for pair in headers if pair[0] != "Content-Length"]
        text = "\n".join(screen_lines(text))
        with self._client.session_transaction() as login:
            session = list(login.items())
        self.seen.append(Seen(status, dict(headers), text, session))
        return self.seen[-1]


class BothSides:
    """스위치를 끄고 켜며 같은 일을 한 번씩 시킨다."""

    def __init__(self, app: Any, monkeypatch: Any) -> None:
        self._app, self._monkeypatch = app, monkeypatch

    def __call__(self, seed: Callable[[], Any], act: Callable[[Visitor, Any], None],
                 new_log: str | None = None) -> list[Seen]:
        """옛 코드와 새 코드가 같은지 보고, 새 코드가 준 것들을 돌려준다.

        new_log: 옛 코드는 조용히 넘기고 새 코드만 남기는 서버 기록. 정확히 한 번 남았는지 보고 나머지를 견준다.
        """
        _, old, old_sides = self._run("", seed, act)
        seen, new, new_sides = self._run("account", seed, act)
        assert old_sides == {False}
        assert new_sides == {True}
        if new_log:
            new = _without_one_log(new, new_log)
        gaps = first_differences(old, new)
        assert not gaps, gaps
        return seen

    def _run(self, areas: str, seed: Callable[[], Any], act: Callable[[Visitor, Any], None]) -> tuple:
        sides: set[bool] = set()
        choose = area_switch._choose

        def watched(area: str) -> bool:
            chosen = choose(area)
            if area == "account":
                sides.add(chosen)
            return chosen

        def visit(planted: Any) -> list[Seen]:
            visitor = Visitor(self._app)
            act(visitor, planted)
            return visitor.seen

        for limiter in self._app.extensions.get("limiter", set()):
            limiter.reset()
        with self._monkeypatch.context() as patch:
            patch.setenv("FOMS_NEW_AREAS", areas)
            patch.setattr(asset_urls, "_WARNED_MISSING", set(NEW_FILES))
            patch.setattr(area_switch, "_choose", watched)
            patch.setattr(os, "urandom", lambda length: b"s" * length)
            patch.setattr(security, "gen_salt", lambda length: "s" * length)
            patch.setattr(session_guard, "new_session_id", _numbered_ids())
            return *run_once(self._monkeypatch, seed, visit), sides


def _without_one_log(trace: str, message: str) -> str:
    """서버 기록 한 줄을 뺀 나머지. 그 줄이 하나가 아니면 넘어진다."""
    lines = trace.split("\n")
    found = [line for line in lines if line.startswith("('log', ") and message in line]
    assert len(found) == 1, found
    lines.remove(found[0])
    return "\n".join(lines)


def _numbered_ids() -> Callable[[], str]:
    """부를 때마다 다른 세션 표지. 두 번 돌려도 같은 차례에 같은 표지가 나온다."""
    ids: Iterator[str] = (f"표지{number}" for number in range(1, 1000))
    return lambda: next(ids)


@pytest.fixture
def both(app: Any, monkeypatch: Any) -> BothSides:
    """옛 코드와 새 코드를 견주는 도구."""
    return BothSides(app, monkeypatch)


class breaking:  # noqa: N801 — with 문에서 부르는 말처럼 읽히게 한다.
    """안에서는 이 표를 건드리는 저장이 모두 실패한다."""

    def __init__(self, model: type, moment: str) -> None:
        self._target = (model, moment, self._fail)

    @staticmethod
    def _fail(*_args: Any) -> None:
        raise RuntimeError("저장하지 못함")

    def __enter__(self) -> None:
        event.listen(*self._target)

    def __exit__(self, *_error: Any) -> None:
        event.remove(*self._target)
