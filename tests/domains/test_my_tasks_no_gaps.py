"""영업 '내 할 일'의 내 일정이 시공일을 빠뜨리지 않는지 — 단계 · AS · 날짜를 섞어 놓고 한 건씩 확인한다.

규칙마다 보는 시험은 다른 파일에 있다. 여기서는 어떻게 섞여도 지켜야 하는 두 가지만 본다.

1. 시공이 안 끝난 내 주문은 내 일정 어딘가에 나온다.
2. 시공이 안 끝난 주문은 다섯 단계가 모두 끝난 것으로 나오지 않는다.
"""

from __future__ import annotations

from itertools import product
from typing import Any

import pytest

from foms.areas.my_tasks.schemas import MyTasks
from models import User
from tests.support.my_tasks_orders import arrived, board, make_seller, opened_as, put_order

BEFORE_DRAWING = ("RECEIVED", "MEASURE")
STAGES = (*BEFORE_DRAWING, "DRAWING", "CONFIRM", "PRODUCTION", "CONSTRUCTION")

PASSED, COMING = "2026-12-20", "2026-12-30"
MEASURED = ("", "추후통보", PASSED, "2026-10-05", COMING)
BUILT = ("", "추후통보", PASSED, COMING)
VISITS = ("", "2026-12-01", "2026-12-28")

#: (주문 상태 글, AS 를 접수했으면 그 상태)
AS_STATES = (("", ""), ("AS_RECEIVED", "RECEIVED"), ("AS_COMPLETED", "COMPLETED"), ("ON_HOLD", "RECEIVED"))


@pytest.fixture
def seller(app) -> User:
    return make_seller()


def _put(seller: User, stage: str, status: str, state: str, measured: str, built: str, visit: str) -> int:
    doc: dict[str, Any] = opened_as(state=state) if state else {}
    schedule = {"measurement": {"date": measured}, "construction": {"date": built}, "as_visit": {"date": visit}}
    columns = {"status": status} if status else {}
    return put_order(seller, stage, measured=measured or None, columns=columns, **{**doc, "schedule": schedule})


def _places(data: MyTasks) -> dict[int, set[tuple[str, str]]]:
    """주문마다 나온 자리: (묶음, 종류). 날짜별 일정은 묶음 자리에 날짜를 적는다."""
    found: dict[int, set[tuple[str, str]]] = {}
    for key in ("overdue", "undated"):
        for row in data[key]:
            found.setdefault(row["id"], set()).add((key, row["kind"]))
    for row in data["builds"]:
        found.setdefault(row["id"], set()).add((row["due"], "construction"))
    for row in data["unbuilt"]:
        found.setdefault(row["id"], set()).add(("undated", "construction"))
    for row in data["schedule"]:
        found.setdefault(row["id"], set()).add((row["date"], row["kind"]))
    for row in data["unplanned"]:
        found.setdefault(row["id"], set()).add(("unplanned", "construction"))
    return found


@pytest.mark.parametrize("stage", STAGES)
def test_시공이_안_끝난_주문은_어떻게_섞여도_내_일정에_나온다(seller, stage):
    cases = {
        _put(seller, stage, status, state, measured, built, visit): (status, state, measured, built, visit)
        for (status, state), measured, built, visit in product(AS_STATES, MEASURED, BUILT, VISITS)
    }
    places = _places(board(seller))
    missing = {}
    for number, case in cases.items():
        _, state, measured, built, _ = case
        seen = places.get(number, set())
        if built == COMING:  # 접수 · 실측 단계에서 AS 를 접수한 주문은 출고 화면처럼 AS 로 가는 날이다.
            kinds = {"construction", "as"} if stage in BEFORE_DRAWING and state == "RECEIVED" else {"construction"}
            fine = any((COMING, kind) in seen for kind in kinds)
        elif built == PASSED:
            fine = ("overdue", "construction") in seen
        elif stage not in BEFORE_DRAWING:
            fine = ("undated", "construction") in seen
        elif state == "COMPLETED":  # AS 만 받고 끝난 주문이다.
            fine = True
        else:
            fine = bool(seen)
        if not fine:
            missing[case] = seen
    assert missing == {}


@pytest.mark.parametrize("stage", STAGES)
def test_시공이_안_끝났으면_남은_단계가_늘_하나_보인다(seller, stage):
    statuses = ("", "WAITING", "TRANSFERRED", "RETURNED", "CONFIRMED", "transferred", "returned")
    for status, old, built in product(statuses, (False, True), ("", "2026-12-24", COMING)):
        doc = {"drawing": {"status": status}} if old else arrived("2026-12-21T10:00", status=status)
        put_order(seller, stage, measured=PASSED, built=built, **doc)
    data = board(seller)
    rows = [*data["builds"], *data["unbuilt"]]
    assert len(rows) == len(statuses) * 6
    for row in rows:
        states = [step["state"] for step in row["steps"]]
        now = states.index("now")
        assert states == ["done"] * now + ["now"] + ["todo"] * (4 - now)
        assert row["steps"][now]["note"]
        if stage != "CONSTRUCTION":
            assert now < 4
