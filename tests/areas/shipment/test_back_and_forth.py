"""옛 코드와 새 코드를 오가도 서로 저장한 값을 그대로 읽는지 본다.

한 줄로 이어진 요청들을 옛 코드로만 보낸 결과와, 요청마다 옛것과 새것을 번갈아 보낸 결과를 견준다.
답과 끝난 뒤 모든 표의 내용이 같으면, 스위치를 켰다가 되돌려도 저장한 값이 어긋나지 않는다.
"""

from __future__ import annotations

from typing import Any, Callable

import pytest

from db import db_session
from foms.platform import area_switch
from models import Order, PartnerOrg, User
from tests.areas.dayoff import seeds as dayoff
from tests.areas.ship_assign import seeds as assign
from tests.areas.ship_assign.both_ways import first_differences, run_once
from tests.areas.ship_assign.conftest import modes, reset_dashboard_cache  # noqa: F401 — 불러오면 쓸 수 있다
from tests.areas.ship_recommend.test_link_changes import Case
from tests.areas.ship_setup import seeds as setup
from tests.areas.shipment.switch_pair import Call, Person, _add, _send

SWITCHES = ("dayoff", "ship_setup", "ship_recommend", "ship_assign", "ship_board")
BOSS = Person("가짜관리자", role="ADMIN", team=None)
SHIPPER = dayoff.SHIPPER
#: 요청 차례(0 부터)를 받아 새 코드로 답할지 정한다.
TURNS = {"새것부터": lambda turn: turn % 2 == 0, "옛것부터": lambda turn: turn % 2 == 1, "모두 새것": lambda turn: True}


def _post(path: str, body: Any = None, who: Person = SHIPPER) -> Call:
    return Call(who, "POST", path, {} if body is None else body)


def _get(path: str, who: Person = SHIPPER) -> Call:
    return Call(who, "GET", path)


def _dayoff(_client: Any) -> list[Call]:
    """신청 · 취소 · 승인 · 거절을 하고, 바뀐 쉬는 날을 양쪽에서 읽는다."""
    dayoff.add_settings()
    dayoff.add_work()
    ask = [_post(dayoff.MINE, {"dates": [day], "memo": "가짜 까닭"}, dayoff.ME)
           for day in ("2027-01-11", "2027-01-12", "2027-01-13", "2027-01-14")]
    read = [_get(dayoff.MINE, dayoff.ME), _get(dayoff.DECIDE), _get(setup.SETTINGS)]
    return [
        *ask, *read,
        _post(f"{dayoff.MINE}/1/cancel", who=dayoff.ME), _post(f"{dayoff.DECIDE}/2/approve"),
        _post(f"{dayoff.DECIDE}/3/approve"), _post(f"{dayoff.DECIDE}/4/reject", {"reason": "일이 많음"}),
        *read, _post(f"{dayoff.DECIDE}/2/approve"), _post(f"{dayoff.MINE}/3/cancel", who=dayoff.ME), *read,
    ]


def _settings(_client: Any) -> list[Call]:
    """설정을 이어서 고친다. 저장마다 판 번호가 하나씩 오르고, 지난 번호는 두 코드 모두 막는다."""
    setup.add_settings()
    read = _get(setup.SETTINGS)
    crew = [{"name": "가짜기사갑", "capacity": 11, "off_dates": ["2026-12-30"]}]
    return [
        read, setup.save(setup.lists(construction_time=["오전"])), read,
        setup.save(setup.lists(construction_workers=crew), version=4), read,
        setup.save(setup.lists(site_extra=["주차"]), version=4), setup.save(setup.lists(site_extra=["주차"]), version=5),
        read, setup.save(setup.lists(), version=6), read, read,
    ]


def _assign(_client: Any) -> list[Call]:
    """시공자 · 시간 · 품목별 시공자를 번갈아 저장한다."""
    assign.add_settings()
    one, two = assign.add_order(), assign.add_order(workers=[])
    path = "/api/erp/shipment/update/"
    return [
        _post(f"{path}{one}", {"construction_workers": [assign.OURS, assign.OURS_2]}),
        _post(f"{path}{one}", {"construction_time": "오후"}), _post(f"{path}{one}", {"site_extra": ["주차 어려움"]}),
        _post(f"{path}{one}", {"construction_workers": [assign.OURS_2]}),
        _post(f"{path}{two}", {"item_workers": {assign.U1: [assign.OURS], assign.U2: [assign.OUTSOURCE]}}),
        _post(f"{path}{two}", {"item_workers": {assign.U1: [assign.OURS_2]}}),
        _post(f"{path}{two}", {"construction_workers": []}), _post(f"{path}{one}", {"site_extra": []}),
    ]


def _recommend(client: Any) -> list[Call]:
    """AS 를 붙인 뒤 곧바로 다른 쪽에서 뗀다."""
    ids = Case(client).ids()
    db_session.query(User).update({User.password: "x"})  # 비밀번호 글자는 만들 때마다 달라 견줄 수 없다.
    db_session.commit()
    path = "/api/erp/shipment/as-recommendations/"
    return [_post(f"{path}apply", ids, BOSS), _post(f"{path}cancel", ids, BOSS)]


def _recommend_twice(client: Any) -> list[Call]:
    """이미 붙인 AS 를 다른 쪽에서 다시 붙이고, 뗀 것도 다시 뗀다."""
    apply, cancel = _recommend(client)
    return [apply, apply, cancel, cancel]


def _wishes(_client: Any) -> list[Call]:
    """협력사 희망일을 확정하고 되돌리고, 시공일을 옮긴다."""
    assign.add_settings()
    org = PartnerOrg(name="가짜협력사")
    db_session.add(org)
    db_session.commit()
    order = Order(
        received_date="2026-12-01", customer_name="가짜손님", phone="010-0000-0000", address="가짜시 가짜구 1",
        product="가짜장", status="DRAWING", erp_stage_code="DRAWING", is_erp_order=True, partner_org_id=org.id,
        structured_data={"workflow": {"stage": "DRAWING"}, "items": [assign.item(assign.U1)],
                         "partner_intake": {"requested_construction": {"date": assign.NEXT, "time": "오후"}}})
    db_session.add(order)
    db_session.commit()
    order_id = order.id
    path = f"/api/erp/shipment/partner-requests/{order_id}/"
    confirm = _post(f"{path}confirm", {"date": assign.DAY, "time": "오전"}, BOSS)
    back = _post(f"{path}revert", who=BOSS)
    move = [_post(f"/api/orders/{order_id}/construction-schedule", {"date": day, "time": "오전"}, BOSS)
            for day in ("2026-12-21", "2026-12-22")]
    return [confirm, back, confirm, confirm, *move, back, confirm]


#: 이름 → (씨앗을 넣고 보낼 요청을 주는 일, 옛 코드가 주는 상태 번호들).
STORIES: dict[str, tuple[Callable[[Any], list[Call]], list[int]]] = {
    "쉬는 날": (_dayoff, [201] * 4 + [200] * 11 + [409] + [200] * 3),
    "출고 설정": (_settings, [200] * 5 + [409] + [200] * 5),
    "배정": (_assign, [200] * 8),
    "AS 추천": (_recommend, [200, 200]),
    "AS 추천을 두 번씩": (_recommend_twice, [200, 200, 200, 409]),
    "협력사 희망일": (_wishes, [200, 200, 200, 409, 200, 200, 200, 200]),
}


def _run(client: Any, monkeypatch: Any, story: Callable[[Any], list[Call]], is_new: Callable[[int], bool]) -> tuple:
    turn, asked = [0], set()

    def choose(area: str) -> bool:
        if area not in SWITCHES:  # 다른 구역의 갈림 줄은 옛 코드로 두고 세지 않는다
            return False
        chosen = is_new(turn[0])
        asked.add((turn[0], chosen))
        return chosen

    def act(planted: tuple) -> list[tuple]:
        ids, calls = planted
        answers = []
        for turn[0], call in enumerate(calls):
            answers.append(_send(client, call, ids))
        return answers

    def seed() -> tuple:
        ids = {person: _add(person) for person in (dayoff.ME, SHIPPER, BOSS)}
        return ids, story(client)

    with monkeypatch.context() as patch:
        patch.setattr(area_switch, "_choose", choose)
        answers, text = run_once(monkeypatch, seed, act)
    lines = [line for line in text.split("\n") if not line.startswith("('sql'")]
    return answers, "\n".join(lines), asked


@pytest.mark.parametrize("turns", TURNS)
@pytest.mark.parametrize("name", STORIES)
def test_each_side_reads_what_the_other_saved(client, monkeypatch, modes, name: str, turns: str) -> None:  # noqa: F811 — 위에서 불러온 준비를 받는다
    story, expected = STORIES[name]
    answers, old, _ = _run(client, monkeypatch, story, lambda turn: False)
    assert [status for status, *_ in answers] == expected
    _, mixed, asked = _run(client, monkeypatch, story, TURNS[turns])
    assert {turn for turn, _ in asked} == set(range(len(answers))), "스위치를 묻지 않고 지나간 요청이 있다"
    assert {chosen for _, chosen in asked} == ({True} if turns == "모두 새것" else {True, False})
    gaps = first_differences(old, mixed)
    assert not gaps, gaps
