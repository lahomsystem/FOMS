"""네이버 옛 함수와 새 함수에 같은 자료를 넣고, 한 일이 똑같은지 견준다.

DB 를 쓰는 함수는 ``twin`` fixture 로 견준다. 자료를 심고 한 줄 부르면 된다::

    from tests.support.naver_twin import CLIENT, DB

    def test_발송_처리가_같다(twin):
        link = linked_household(order, snapshot, order_no="N-1")
        twin.same("fulfillment:dispatch_order", DB, CLIENT, link_id=link.id,
                  wire=[{"data": {"successProductOrderIds": ["P-1"], "failProductOrderInfos": []}}])

DB 가 필요 없는 함수는 fixture 도 필요 없다::

    same_answer("mapping:extract_claim", detail)

이름은 ``옛 파일 이름:함수 이름`` 이다. 새 함수는 ``tools/qa/moves/naver/R18-whole.json`` 에서 찾는다. 표에 없는 것은
``(옛 함수, 새 함수)`` 로 넘긴다.

견주는 것(``BRANCHES``):
    돌려준 값 · 낸 오류의 종류와 글 · 넣은 자료가 바뀐 모습 / 네이버로 보낸 요청 / 대기열에 넣은 일과 알림 /
    바뀐 DB 줄 / 일어난 차례(요청 · 대기열 · commit · rollback · 기다림이 섞인 순서.
    ``함수 끝`` 뒤의 commit 은 틀이 부른 쪽을 대신해 한 것이다). dict 와 JSON 은 칸 차례까지 본다.
    로그는 견주지 않는다.

넣을 자료:
    ``DB`` 는 세션, ``CLIENT`` 는 가짜 전송을 끼운 진짜 클라이언트로 바뀐다. DB 에서 읽은 줄(ORM)은 그대로 넘기면 옛것과
    새것이 저마다 다시 읽는다. 쪽마다 새로 만들어야 하는 것은 ``fresh(lambda side: ...)`` 로 넘긴다. ``side.session`` ·
    ``side.client`` · ``side.of("mapping:이름")`` 을 쓸 수 있다.

``same`` 에 더 줄 수 있는 것:
    wire     네이버의 답. 차례대로 쓸 목록이나 ``(방식, 길, 보낸 것) -> 답`` 함수. 답은 dict, ``(상태, 몸)``,
             ``(상태, 몸, 머리글)``, 낼 오류 가운데 하나다. 토큰은 알아서 답한다. 안 주면 요청이 나가는 순간 시험이 실패한다.
    error    오류가 나야 맞는 시험이면 그 오류의 이름. 안 적었는데 양쪽이 똑같이 오류를 내면 실패한다.
    request  주소 함수를 견줄 때 ``app.test_request_context`` 에 줄 것. 예: ``{"path": "/admin/…", "method": "POST", "json": {}}``
    user_id  그 요청을 보낸 사람.

``same`` 이 끝나면 DB 에는 새 함수가 남긴 모습이 있다. 한 시험에서 두 번 부르면 둘째는 그 모습에서 시작한다.
``same`` 은 새 함수가 한 일(``Seen``)을 돌려준다. 정말 그 길을 지났는지 ``seen.wire`` · ``seen.db`` 등으로 확인할 수 있다.

바꿔 끼우기:
    시각 · 난수 · 기다림 · 클라이언트 만들기 · 대기열 · 푸시는 이미 가짜다. 다른 것은 ``twin.swap("파일:이름", 가짜)`` 로
    바꾼다. 옛 자리와 새 자리, 그 이름을 가져다 쓰는 모듈까지 함께 바뀐다. ``twin.watch("파일:이름", 답)`` 은 부른 것도 적는다.
    표에 없는 이름은 ``"foms.services.notifications.facts:safe_facts"`` 처럼 모듈 길로 적는다.

SQLite 로는 안 되는 것(잠금 · JSONB 질의)은 ``pg_twin`` 을 쓴다. 자료는 ``pg_twin.session`` 에 심는다. 이때 인자로 받은 세션이
아니라 ``db_session`` 을 스스로 쓰는 함수는 여전히 SQLite 를 보므로 ``pg_twin`` 으로 견줄 수 없다.
"""

from __future__ import annotations

import copy
import dataclasses
import datetime as dt
import difflib
from collections.abc import Callable, Iterator
from contextlib import contextmanager, nullcontext
from typing import Any
from unittest import mock

import sqlalchemy as sa
from sqlalchemy.orm import Session, scoped_session

from tests.support.naver_twin_stage import NoWire, Seen, Wire, journal, load_all, note, pair, places, stage
from tests.support.naver_twin_start import start_of
from tests.support.naver_twin_text import Writer, real_now
from tests.support.naver_wire_client import build_wire_client

#: 견주는 동안 멈춰 있는 시각.
NOW = dt.datetime(2026, 9, 15, 3, 0, tzinfo=dt.timezone.utc)
RESULT, WIRE, QUEUE, ROWS, ORDER = BRANCHES = (
    "돌려준 값", "네이버로 보낸 요청", "대기열과 알림", "바뀐 DB 줄", "일어난 차례")


class _Mark:
    def __init__(self, name: str) -> None:
        self.name = name

    def __repr__(self) -> str:
        return self.name


DB = _Mark("DB")
CLIENT = _Mark("CLIENT")


@dataclasses.dataclass(frozen=True)
class fresh:  # noqa: N801 - 부르는 쪽에서 함수처럼 쓴다
    """옛것과 새것에 저마다 새로 만들어 넣을 자료."""

    make: Callable[[Side], Any]


class Side:
    """옛것이나 새것 한쪽을 돌리는 동안의 것들."""

    def __init__(self, new: bool, session: Any, seen: Seen, wire: Wire) -> None:
        self.new, self.session, self.seen, self.wire = new, session, seen, wire

    def of(self, name: str) -> Any:
        """그 이름의 이쪽 것(옛 클래스나 새 클래스 등)."""
        return pair(name)[self.new]

    @property
    def client(self) -> Any:
        """가짜 전송을 끼운 이쪽 클라이언트."""
        old_home = places("client:NaverCommerceClient")[0][0]
        with mock.patch.multiple(old_home, NaverCommerceClient=self.of("client:NaverCommerceClient"),
                                 MemoryTokenCache=self.of("client:MemoryTokenCache")):
            return build_wire_client(self.wire)[0]

    def give(self, value: Any) -> Any:
        """넣을 자료를 이쪽 것으로 바꾼다. 한쪽이 고친 것이 다른 쪽에 보이지 않게 베껴 넣는다."""
        if value is DB or isinstance(value, (Session, scoped_session)):
            if self.session is None:
                raise TypeError("same_answer 는 DB 없이 돕니다. DB 를 쓰는 함수는 twin fixture 로 견주세요.")
            return self.session
        if value is CLIENT:
            return self.client
        if isinstance(value, fresh):
            return value.make(self)
        if type(value) in (list, tuple, set):
            return type(value)(self.give(item) for item in value)
        if type(value) is dict:
            return {key: self.give(item) for key, item in value.items()}
        state = sa.inspect(value, raiseerr=False)
        if hasattr(state, "identity") and not isinstance(value, type):
            if state.identity is None or self.session is None:
                raise TypeError("DB 에 없는 줄은 fresh(lambda side: ...) 로 넘겨 주세요.")
            return self.session.get(type(value), state.identity)
        return value if callable(value) else copy.deepcopy(value)


class Twin:
    """옛것과 새것을 같은 출발선에서 한 번씩 돌려 견준다."""

    def __init__(self, session: Any = None, app: Any = None) -> None:
        self.session = session
        #: 멈춰 둘 시각. 시험이 바꿔도 된다.
        self.now = NOW
        #: False 로 두면 대기열을 쓸 수 없는 때를 흉내 낸다.
        self.queue_on = True
        self._app = app
        self._swaps: dict[str, Callable[[Seen], Any]] = {}

    def swap(self, name: str, fake: Any) -> None:
        """양쪽에서 그 이름을 가짜로 바꾼다."""
        places(name)
        self._swaps[name] = lambda _seen: fake

    def watch(self, name: str, answer: Any = None) -> None:
        """양쪽에서 그 이름을 가짜로 바꾸고, 부른 것을 '대기열과 알림' 갈래에 적는다. 답이 함수면 불러서 답한다."""
        places(name)
        attr = name.partition(":")[2]

        def build(seen: Seen) -> Any:
            def fake(*args: Any, **kwargs: Any) -> Any:
                note(seen, f"부름 {attr}", args, kwargs)
                return answer(*args, **kwargs) if callable(answer) else copy.deepcopy(answer)

            return fake

        self._swaps[name] = build

    def same(self, what: str | tuple[Any, Any], *args: Any, error: str | None = None, **options: Any) -> Seen:
        """옛것과 새것이 한 일이 같은지 본다. 다르면 다른 줄을 보여 주며 실패한다."""
        __tracebackhide__ = True
        old, new = self.both(what, *args, **options)
        apart = differences(old, new)
        if apart:
            raise AssertionError("옛것과 새것이 다릅니다.\n\n" + "\n\n".join(
                f"[{branch}]\n{lines}" for branch, lines in apart.items()))
        got = type(new.error).__name__ if new.error else None
        if got != error:
            raise AssertionError(f"양쪽이 똑같이 {got or '오류 없이 끝남'} 인데, 시험이 기다린 것은 "
                                 f"{error or '오류 없이 끝남'} 입니다. {new.error or ''}") from new.error
        return new

    def both(self, what: str | tuple[Any, Any], *args: Any, wire: Any = None, request: dict | None = None,
             user_id: int | None = None, **kwargs: Any) -> tuple[Seen, Seen]:
        """옛것과 새것을 돌려 한 일을 돌려준다. 끝난 뒤 DB 에는 새것이 남긴 모습이 있다."""
        load_all()
        targets = pair(what) if isinstance(what, str) else what
        done: list[Seen] = []
        # 두 쪽이 같은 때를 기준으로 DB 시각을 가린다. 따로 재면 시험이 심은 줄이 한쪽에서만 가려진다.
        writer = Writer(real_now())
        with start_of(self.session) if self.session is not None else nullcontext() as start:
            for new, target in enumerate(targets):
                if start:
                    start.restore()
                seen = Seen()
                side = Side(bool(new), self.session, seen, Wire(seen, wire))
                with stage(side, self._swaps, self.now, self.queue_on):
                    self._run(side, target, args, kwargs, request, user_id, start, writer)
                done.append(seen)
        lost = [line for seen in done for line in seen.unanswered]
        if lost:
            raise NoWire("답을 정해 주지 않은 요청이 네이버로 나가려 했습니다. wire 에 답을 적어 주세요: " + " · ".join(lost))
        return done[0], done[1]

    def _run(self, side: Side, target: Callable, args: tuple, kwargs: dict, request: dict | None,
             user_id: int | None, start: Any, writer: Writer) -> None:
        seen = side.seen
        given = [side.give(value) for value in args], {key: side.give(value) for key, value in kwargs.items()}
        if self.session is not None:
            self.session.commit()
        extra: dict[str, Any] = {}
        stuck = ""
        with journal(seen) if start else nullcontext(), self._request(request, user_id) as web:
            try:
                seen.result = target(*given[0], **given[1])
                if web:
                    seen.result = self._app.make_response(seen.result)
                    extra = {"로그인 세션": dict(web.session)}
                if isinstance(seen.result, Iterator):
                    seen.result = list(seen.result)
            except Exception as error:  # noqa: BLE001 - 낸 오류도 견줄 거리다
                seen.error = error
            seen.order.append("함수 끝")
            plain = [value for value in (*given[0], *given[1].values()) if not hasattr(value, "_transport")]
            told = writer.write({"답": seen.result, "오류": seen.error, "넣은 자료의 끝 모습": plain, **extra})
            if start and not web:
                stuck = self._settle()
        if start:
            self.session.rollback()
            seen.db = {table: [writer.write(row) for row in rows] for table, rows in start.changes().items()}
            if stuck:
                seen.db["(남은 것을 commit 하지 못함)"] = [stuck]
        seen.text = {
            RESULT: told,
            WIRE: writer.write(seen.wire),
            QUEUE: writer.write(seen.queue),
            ROWS: "\n".join(f"{table} {row}" for table, rows in seen.db.items() for row in rows),
            ORDER: "\n".join(seen.order),
        }

    def _settle(self) -> str:
        """부른 쪽이 하듯 남은 것을 commit 한다. 요청으로 부른 주소 함수에는 하지 않는다(스스로 commit 해야 남는다)."""
        session = self.session() if isinstance(self.session, scoped_session) else self.session
        with mock.patch.object(session, "expire_on_commit", False):  # 돌려준 줄을 시험이 읽을 수 있게
            try:
                session.commit()
            except Exception as error:  # noqa: BLE001 - commit 하지 못하는 것도 견줄 거리다
                session.rollback()
                return f"{type(error).__name__}: {error}"
        return ""

    @contextmanager
    def _request(self, request: dict | None, user_id: int | None) -> Iterator[Any]:
        """주소 함수가 도는 요청 하나를 연다."""
        if request is None:
            with self._app.app_context() if self._app else nullcontext():
                yield None
            return
        from flask import g, session

        from models import User

        with self._app.test_request_context(**request) as web:
            g.request_id = "twin-request"
            g.current_user = self.session.get(User, user_id) if user_id else None
            if user_id:
                session["user_id"] = user_id
            yield web


def same_answer(what: str | tuple[Any, Any], *args: Any, **options: Any) -> Seen:
    """DB 없이 도는 옛 함수와 새 함수가 같은 답을 내는지 본다."""
    __tracebackhide__ = True
    return Twin().same(what, *args, **options)


def differences(old: Seen, new: Seen) -> dict[str, str]:
    """갈래마다 다른 줄. 같으면 빈 dict 다."""
    return {branch: "\n".join(difflib.unified_diff(old.text[branch].splitlines(), new.text[branch].splitlines(),
                                                   "옛것", "새것", lineterm="", n=2))
            for branch in BRANCHES if old.text[branch] != new.text[branch]}
