"""같은 요청들을 옛 코드와 새 코드로 한 번씩 보내 견준다. 쉬는 날과 출고 설정 시험이 함께 쓴다."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from sqlalchemy import event

from db import db_session
from foms.platform import area_switch
from models import User
from tests.areas.ship_assign.both_ways import answer, first_differences, run_once

AJAX = {"X-Requested-With": "XMLHttpRequest"}


@dataclass(frozen=True)
class Person:
    """시험에 나오는 사람. 아이디는 이름과 같다."""

    name: str
    role: str = "STAFF"
    team: str | None = "SHIPMENT"
    active: bool = True


@dataclass(frozen=True)
class Call:
    """요청 하나. ``build`` 는 올릴 파일처럼 보낼 때마다 새로 만들어야 하는 것을 준다."""

    who: Person | None
    method: str
    path: str
    json: Any = None
    headers: dict[str, str] = field(default_factory=dict)
    build: Callable[[], dict[str, Any]] = dict


def _add(person: Person) -> int:
    user = User(username=person.name, password="x", role=person.role, team=person.team, name=person.name,
                is_active=person.active)
    db_session.add(user)
    db_session.commit()
    return user.id


def _send(client: Any, call: Call, ids: dict[Person, int]) -> tuple:
    with client.session_transaction() as login:
        login.clear()
        if call.who:
            login.update(user_id=ids[call.who], username=call.who.name, role=call.who.role)
    body = {} if call.json is None else {"json": call.json}
    response = client.open(call.path, method=call.method, headers={**AJAX, **call.headers}, **body, **call.build())
    if response.mimetype.startswith("image/"):
        response.set_data(response.get_data().hex())  # 그림은 글자로 읽을 수 없다.
    return answer(response)


class SwitchPair:
    """스위치 하나를 끄고 켜며 같은 요청을 보낸다."""

    def __init__(self, client: Any, monkeypatch: Any, modes: dict[str, str], switch: str) -> None:
        self._client, self._monkeypatch, self._modes, self._switch = client, monkeypatch, modes, switch

    def __call__(self, seed: Callable[[], Any], calls: list[Call]) -> list[tuple[int, str]]:
        """옛 코드와 새 코드가 같은지 보고, 새 코드가 준 ``(상태, 글자)`` 들을 준다.

        SQL 문장은 견주지 않는다. 설정을 읽고 쓰는 길이 달라 문장 수가 다르다. 잠근 표와 그 차례, 끝난 뒤 표의
        내용은 견준다.
        """
        _, old, sides = self._run("old", seed, calls)
        assert True not in sides
        answers, new, sides = self._run("all", seed, calls)
        assert False not in sides
        gaps = first_differences(old, new)
        assert not gaps, gaps
        return [(status, text) for status, _headers, text in answers]

    def _run(self, mode: str, seed: Callable[[], Any], calls: list[Call]) -> tuple[list[tuple], str, list[bool]]:
        people = list(dict.fromkeys(call.who for call in calls if call.who))
        sides: list[bool] = []
        locked: list[str] = []
        choose = area_switch._choose

        def watched(area: str) -> bool:
            chosen = choose(area)
            if area == self._switch:
                sides.append(chosen)
            return chosen

        def planted() -> dict[Person, int]:
            ids = {person: _add(person) for person in people}
            seed()
            return ids

        def on_query(state: Any) -> None:
            if getattr(state.statement, "_for_update_arg", None) is not None:
                table = state.bind_mapper.local_table.name
                if locked[-1:] != [table]:  # 새 설정 문은 이미 잠근 줄을 쓰기 앞에 한 번 더 잠근다.
                    locked.append(table)

        def act(ids: dict[Person, int]) -> list[tuple]:
            event.listen(db_session, "do_orm_execute", on_query)
            try:
                return [_send(self._client, call, ids) for call in calls]
            finally:
                event.remove(db_session, "do_orm_execute", on_query)

        self._modes[self._switch] = mode
        with self._monkeypatch.context() as patch:
            patch.setattr(area_switch, "_choose", watched)
            answers, text = run_once(self._monkeypatch, planted, act)
        lines = [line for line in text.split("\n") if not line.startswith("('sql'")]
        return answers, "\n".join([f"잠금 {locked}", *lines]), sides
