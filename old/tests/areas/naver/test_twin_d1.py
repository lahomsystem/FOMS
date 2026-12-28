"""전체 내역에서 내 것만 볼 때 나오는 집과 단추 숫자가 옛 코드와 같은지 견준다.

옛 코드는 프리랜서인지를 조건을 만들 때 스스로 물었고, 새 코드는 부르는 쪽에서 받는다.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import pytest

from db import db_session
from models import ExternalOrderLink, OrderAssignment, OrderFreelancerLink, User
from tests.areas.naver.samples import link, order
from tests.areas.naver.shop import PHONES
from tests.support.naver_twin import DB, pair, same_answer

VIEWER = "naver_ingest:_viewer_is_freelancer"
COUNTS = ("_status_group_counts", "_place_pending_group_count",
          "_dispatch_pending_group_count", "_relation_group_count")
FINDS = ["", "홍길동", "N-MINE", "없는말", PHONES[0][-4:], "%", "12345678901"]


def _user(name: str) -> int:
    made = User(username=name, password="x", name=name, role="STAFF", team="SALES", is_active=True)
    db_session.add(made)
    db_session.flush()
    return made.id


def _assign(owner: Any, user_id: int, *, active: bool = True, domain: str = "SALES") -> None:
    db_session.add(OrderAssignment(order_id=owner.id, domain=domain, user_id=user_id, source="INITIAL_OWNER",
                                   active=active, assigned_by_user_id=user_id))


@pytest.fixture
def shop(twin) -> dict[str, Any]:
    """나와 남이 맡은 주문, 예전에 맡았던 주문, 그림만 맡은 주문, 프리랜서로 이어진 주문, 주문 없는 집."""
    me, other = _user("me"), _user("other")
    mine, past, drawing, others, freelance = (order(phone=PHONES[at % 3]) for at in range(5))
    trashed = order(trashed=True)
    _assign(mine, me)
    _assign(past, me, active=False)
    _assign(drawing, me, domain="DRAWING")
    _assign(others, other)
    _assign(trashed, me)
    for one, user_id in ((freelance, me), (trashed, me), (others, other)):
        db_session.add(OrderFreelancerLink(order_id=one.id, user_id=user_id, relation="CREATOR"))
    link(mine, "N-MINE", 1)
    link(mine, "N-MINE", 2)
    link(mine, "N-MINE-ADD", 1, relation="ADDON")
    link(past, "N-PAST", 1)
    link(drawing, "N-DRAWING", 1)
    link(others, "N-OTHER", 1, relation="REPAY")
    link(freelance, "N-FREE-1", 1, relation="REPAY")
    link(freelance, "N-FREE-2", 1)
    link(freelance, "N-FREE-3", 1, relation="ADDON")
    link(trashed, "N-TRASH", 1)
    link(None, "N-LOOSE", 1)
    for made in db_session.query(ExternalOrderLink):
        made.recipient_name = "홍길동"
        made.recipient_phone_digits = PHONES[0]
        made.place_order_status = "OK" if made.external_order_no in ("N-FREE-1", "N-FREE-2") else "NOT_YET"
    db_session.commit()
    return {"me": me, "orders": [mine.id, freelance.id]}


def _both(name: str, run: Callable[..., Any], *, freelancer: bool) -> tuple[Callable, Callable]:
    """옛 함수는 그대로 부르고, 새 함수에는 프리랜서일 때만 그렇다고 알린다. 안 알리면 직원이다."""
    old, new = pair(f"naver_ingest:{name}")
    told = {"mine_is_freelancer": True} if freelancer else {}
    return lambda session: run(old, session, {}), lambda session: run(new, session, told)


def _sql(clause: Any) -> str | None:
    return None if clause is None else str(clause.compile(compile_kwargs={"literal_binds": True}))


def _found(function: Callable, session: Any, extra: dict[str, Any], find: str, user_id: int | None) -> list[str]:
    query = function(session.query(ExternalOrderLink.external_id), find=find, mine_user_id=user_id, **extra)
    return sorted(key for key, in query)


@pytest.mark.parametrize("freelancer", [False, True])
def test_내_것만_볼_때_나오는_줄이_같다(twin, shop, freelancer):
    twin.swap(VIEWER, lambda: freelancer)
    finds = [*FINDS, *map(str, shop["orders"])]

    def run(function: Callable, session: Any, extra: dict[str, Any]) -> list[list[str]]:
        return [_found(function, session, extra, find, user_id) for user_id in (shop["me"], None) for find in finds]

    answers = twin.same(_both("_apply_history_scope", run, freelancer=freelancer), DB).result
    mine, everything = answers[0], answers[len(finds)]
    expected = {"N-FREE-1", "N-FREE-2", "N-FREE-3", "N-TRASH"} if freelancer else {"N-MINE", "N-MINE-ADD", "N-TRASH"}
    assert {key[2:].rsplit("-", 1)[0] for key in mine} == expected
    assert len(everything) == 11


@pytest.mark.parametrize("freelancer", [False, True])
def test_내_것만_남기는_조건의_SQL_이_같다(twin, freelancer):
    twin.swap(VIEWER, lambda: freelancer)
    old, new = pair("naver_ingest:_history_mine_clause")
    seen = twin.same((lambda: _sql(old("7")), lambda: _sql(new("7", is_freelancer=freelancer))))
    assert ("order_freelancer_links" in seen.result) is freelancer


@pytest.mark.parametrize("typed", [
    None, "", "   ", "  홍길동 ", "가" * 200, "%", "0101-1112", "123456789", "1234567890", "12가34", "007"])
def test_찾는_말을_다듬어_만든_조건이_같다(typed):
    def both(at: int) -> Callable[[], tuple[str, str | None]]:
        term, clause = pair("naver_ingest:_history_find_term")[at], pair("naver_ingest:_history_find_clause")[at]
        return lambda: (term(typed), _sql(clause(term(typed))))

    found, clause = same_answer((both(0), both(1))).result
    assert (clause is None) is (not found)
    assert ("order_id = " in (clause or "")) is (typed in ("0101-1112", "123456789", "12가34", "007"))


@pytest.mark.parametrize("name", COUNTS)
def test_내_것만_볼_때_단추_숫자가_같다(twin, shop, name):
    answers = {}
    for freelancer in (False, True):
        twin.swap(VIEWER, lambda freelancer=freelancer: freelancer)

        def run(function: Callable, session: Any, extra: dict[str, Any]) -> list[Any]:
            return [function(session, find=find, mine_user_id=user_id, **extra)
                    for user_id in (shop["me"], None) for find in FINDS]

        answers[freelancer] = twin.same(_both(name, run, freelancer=freelancer), DB).result
    assert answers[False][0] != answers[True][0], "두 사람의 답이 같으면 프리랜서인지를 넘기는지 알 수 없다"
    assert answers[False][len(FINDS):] == answers[True][len(FINDS):]


@pytest.mark.parametrize("freelancer", [False, True])
@pytest.mark.parametrize("query", [
    "", "?mine=0", "?q=N-MINE", "?rel=ADDON_REPAY", "?place=PENDING", "?dispatch=PENDING"])
def test_전체_내역_탭의_줄과_숫자가_같다(twin, shop, freelancer, query):
    twin.swap("foms.services.auth.freelancer_scope:is_freelancer_user", lambda _user: freelancer)

    def run(function: Callable) -> Callable:
        return lambda session: json.dumps(function(session), ensure_ascii=False,
                                          default=lambda value: getattr(value, "id", None) or str(value))

    old, new = pair("naver_ingest:_history_view")
    seen = twin.same((run(old), run(new)), DB, request={"path": f"/admin/naver-ingest/workbench{query}"},
                     user_id=shop["me"])
    assert ("N-FREE-1" in seen.result.get_data(as_text=True)) is (
        query == "?mine=0" or freelancer and query not in ("?q=N-MINE", "?place=PENDING"))
