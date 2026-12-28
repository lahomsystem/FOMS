"""작업판 목록과 AS 주문 찾기가 옛것과 같은 SQL 로 같은 주문을 고르는지 견준다."""

from __future__ import annotations

from collections.abc import Callable
from types import SimpleNamespace
from typing import Any

import pytest

import foms.services.drawing.as_search as old_search
import foms.services.drawing_workbench_read_model as old
from db import db_session
from foms.services.datetime_kst import now_utc_naive
from models import Order, OrderConstructionAttempt, OrderFreelancerLink, PartnerOrg
from tests.areas.drawing_workbench.board_sides import changed_order, same
from tests.areas.drawing_workbench.drawer_world import DAY, TODAY, at

import foms.areas.drawing_workbench.queries.as_search as new_search_reads  # isort: skip
import foms.areas.drawing_workbench.queries.read_model as new  # isort: skip
import foms.areas.drawing_workbench.service.as_search as new_search  # isort: skip
from tests.support.short_ids import short

TODAY_TEXT = TODAY.isoformat()


@pytest.fixture(autouse=True)
def _app(client: Any) -> None:
    """DB 를 쓸 수 있게 앱을 띄운다."""


def _base() -> Any:
    return db_session.query(Order).filter(Order.active_filter(), Order.is_erp_order.is_(True))


def _both(call: Callable[[Any], Any]) -> Any:
    """옛 모듈과 새 모듈로 부른 답과 SQL 이 같은지 보고 답을 준다."""
    return same(lambda: call(old), lambda: call(new))[0]


# ---- 도면 목록 -------------------------------------------------------------------------------------------
#: 이름 → (주문을 만드는 값, 기본 목록에 드는가, 수령 확정까지 볼 때 드는가)
QUEUE: dict[str, tuple[dict[str, Any], bool, bool]] = {
    "도면": ({}, True, True),
    "도면 한글": ({"stage": "도면"}, True, True),
    "미러만 도면": ({"stage": "ORDER", "columns": {"erp_stage_code": "DRAWING"}}, True, True),
    "문서만 도면": ({"columns": {"erp_stage_code": "ORDER"}}, True, True),
    "접수": ({"stage": "ORDER"}, False, False),
    "지운 주문": ({"deleted": True}, False, False),
    "단계 없음": ({"columns": {"erp_stage_code": None, "structured_data": None}}, False, False),
    "깨진 문서": ({"stage": "ORDER", "columns": {"structured_data": ["깨짐"]}}, False, False),
    "시공 뒤 수정 요청": ({"stage": "COMPLETED", "drawing_status": "RETURNED"}, True, True),
    "안쪽 칸만 수정 요청": ({"stage": "COMPLETED", "drawing": {"status": "RETURNED"}}, True, True),
    "접수 확정": ({"stage": "ORDER", "drawing_status": "CONFIRMED"}, False, True),
    "안쪽 칸만 접수 확정": ({"stage": "ORDER", "drawing": {"status": "CONFIRMED"}}, False, True),
    "컨펌 전달": ({"stage": "CONFIRM", "drawing_status": "TRANSFERRED"}, True, True),
    "컨펌 안쪽 전달": ({"stage": "고객컨펌", "drawing": {"status": "TRANSFERRED"}}, True, True),
    "생산 전달": ({"stage": "생산", "drawing_status": "TRANSFERRED"}, True, True),
    "시공 전달": ({"stage": "CONSTRUCTION", "drawing_status": "TRANSFERRED"}, False, False),
    "컨펌 확정": ({"stage": "CONFIRM", "drawing_status": "CONFIRMED"}, True, True),
    "컨펌 안쪽 확정": ({"stage": "고객컨펌", "drawing": {"status": "CONFIRMED"}}, True, True),
    "생산 확정": ({"stage": "PRODUCTION", "drawing_status": "CONFIRMED"}, False, True),
    "컨펌 대기": ({"stage": "CONFIRM"}, False, False),
    "AS 그리는 중": ({"stage": "COMPLETED", "as_drawing_status": "IN_PROGRESS", "columns": {"as_axis_status": "OPEN"}}, True, True),
    "AS 확정": ({"stage": "COMPLETED", "as_drawing_status": "CONFIRMED", "columns": {"as_axis_status": "OPEN"}}, False, True),
    "AS 접수 없음": ({"stage": "COMPLETED", "as_drawing_status": "IN_PROGRESS"}, False, False),
    "AS 도면 없음": ({"stage": "COMPLETED", "columns": {"as_axis_status": "OPEN"}}, False, False),
    "완료": ({"stage": "COMPLETED"}, False, False),
    "AS 단계": ({"stage": "CS"}, False, False),
    "완료 한글": ({"stage": "완료"}, False, False),
}
ENDED = ("완료", "AS 단계", "완료 한글")


def _queue() -> dict[int, str]:
    """목록에 나올 수 있는 모든 모양의 주문. 차례대로 하루씩 나중에 만들었다."""
    names = {}
    for number, (name, (made, *_)) in enumerate(QUEUE.items()):
        columns = {"created_at": at(number * DAY), "customer_name": f"CLAUDE-TEST-{name}", **made.get("columns", {})}
        names[changed_order(**{**made, "columns": columns})] = name
    return names


@pytest.mark.parametrize("confirmed", [False, True])
def test_queue(confirmed: bool) -> None:
    names = _queue()
    ids = _both(lambda code: code.fetch_drawing_seed_order_ids(_base(), include_confirmed=confirmed))
    assert [names[number] for number in ids] == [name for name, row in reversed(QUEUE.items()) if row[1 + confirmed]]


@pytest.mark.parametrize("confirmed", [False, True])
def test_queue_with_a_search_adds_ended_orders(confirmed: bool) -> None:
    """검색어가 있으면 시공이 끝난 주문도 찾는다. 검색에 안 맞는 끝난 주문은 넣지 않는다."""
    names = _queue()
    clause = Order.customer_name != "CLAUDE-TEST-AS 단계"
    plain = _both(lambda code: code.fetch_drawing_seed_order_ids(_base(), include_confirmed=confirmed))
    more = _both(lambda code: code.fetch_drawing_seed_order_ids(_base(), include_confirmed=confirmed, as_search_clause=clause))
    added = {names[number] for number in set(more) - set(plain)}
    assert added == {"완료", "완료 한글", "AS 접수 없음", "AS 도면 없음"} | (set() if confirmed else {"AS 확정"})
    assert set(plain) < set(more)


@pytest.mark.parametrize(("cap", "warned"), [(1, True), (2, True), (3, False)])
def test_queue_limit(cap: int, warned: bool, caplog: pytest.LogCaptureFixture) -> None:
    made = [changed_order(columns={"created_at": at(sec)}) for sec in (1, 2)]
    ids = _both(lambda code: code.fetch_drawing_seed_order_ids(_base(), cap=cap, include_confirmed=True))
    assert ids == made[::-1][:cap]
    texts = [(r.levelname, r.getMessage()) for r in caplog.records if "read_model" in r.name]
    assert len(texts) == (2 if warned else 0) and len(set(texts)) == bool(warned)


def test_defaults_are_the_same() -> None:
    """부르는 쪽이 적지 않은 값(확정까지 볼지, 몇 건까지)도 같다."""
    assert (new.PRODUCTION_TAB_CAP, new.BOARD_PRODUCTION_CAP) == (old.PRODUCTION_TAB_CAP, old.BOARD_PRODUCTION_CAP) == (1000, 300)
    for name in ("build_drawing_queue_filter", "fetch_drawing_seed_order_ids"):
        defaults = [getattr(code, name).__kwdefaults__ for code in (old, new)]
        assert defaults[0] == defaults[1] and defaults[1]["include_confirmed"] is False


def test_confirmed_count() -> None:
    _queue()
    changed_order(drawing_status="RETURNED", drawing={"status": "CONFIRMED"})
    changed_order(drawing_status="", drawing={"status": "CONFIRMED"})
    assert _both(lambda code: code.count_confirmed_drawing_orders(_base())) == 6


# ---- 생산 칸 · 판 ----------------------------------------------------------------------------------------
def _production() -> dict[int, str]:
    rows = {"생산": {"stage": "PRODUCTION"}, "생산 날짜 없음": {"stage": "생산", "due_in": None},
            "시공 오늘": {"stage": "CONSTRUCTION", "due_in": 0}, "시공 지남": {"stage": "CONSTRUCTION", "due_in": -1},
            "시공 사흘 뒤": {"stage": "시공", "due_in": 3}, "시공 시작함": {"stage": "CONSTRUCTION", "due_in": 3},
            "생산 수정 요청": {"stage": "PRODUCTION", "due_in": 9, "drawing_status": "RETURNED"},
            "생산 고치는 중": {"stage": "PRODUCTION", "due_in": 8, "drawing_fix": {"log": []}}, "도면": {}}
    names = {changed_order(**made): name for name, made in rows.items()}
    started = next(number for number, name in names.items() if name == "시공 시작함")
    db_session.add(OrderConstructionAttempt(order_id=started, status="IN_PROGRESS", is_current=True))
    db_session.commit()
    return names


@pytest.mark.parametrize(("cap", "hidden"), [(99, 0), (6, 0), (2, 2)])
def test_production_tab(cap: int, hidden: int) -> None:
    names = _production()
    found = _both(lambda code: code.fetch_production_tab_order_ids(_base(), today=TODAY_TEXT, cap=cap))
    rest = ["시공 오늘", "시공 사흘 뒤", "생산", "생산 날짜 없음"][:cap]
    assert [names[n] for n in found["order_ids"]] == ["생산 수정 요청", "생산 고치는 중", *rest]
    assert found["hidden"] == hidden


@pytest.mark.parametrize("asked", [[], [987654], None])
def test_production_count(asked: list[int] | None) -> None:
    made = list(_production())[::-1]
    ids = made if asked is None else asked

    def run(code: Any) -> Any:
        rows, count = code.hydrate_with_production_count(_base(), ids, today=TODAY_TEXT)
        return [row.id for row in rows], count

    assert _both(run) == ([] if asked is not None else ids, 6)


def test_production_count_with_one_or_missing_order() -> None:
    """남은 주문이 없으면 0 이고, 그사이 사라진 번호는 빠진다."""
    number = changed_order()

    def run(code: Any, ids: list[int]) -> Any:
        rows, count = code.hydrate_with_production_count(_base(), ids, today=TODAY_TEXT)
        return [row.id for row in rows], count

    assert _both(lambda code: run(code, [])) == ([], 0)
    assert _both(lambda code: run(code, [987654, number])) == ([number], 0)


@pytest.mark.parametrize("cap", [1, 3, 99])
def test_board_rows(cap: int, caplog: pytest.LogCaptureFixture) -> None:
    names = _production()
    end = TODAY.replace(day=TODAY.day + 5).isoformat()
    rows = _both(lambda code: code.fetch_board_production_rows(_base(), today=TODAY_TEXT, start=TODAY_TEXT, end=end, cap=cap))
    assert [names[row["id"]] for row in rows][:3] == ["시공 오늘", "시공 사흘 뒤", "생산"][:cap]
    texts = [r.getMessage() for r in caplog.records if "read_model" in r.name]
    assert len(texts) == (0 if cap == 99 else 2) and len(set(texts)) == (cap != 99)


# ---- AS 도면을 시작할 주문 찾기 ----------------------------------------------------------------------------
def _find(asked: Any, user: Any = None) -> list[dict[str, Any]]:
    return same(*[lambda code=code: code.search_ended_orders(db_session, asked, user) for code in (old_search, new_search)])[0]


def _named(name: str, sec: int = 0, **more: Any) -> int:
    columns = {"customer_name": f"CLAUDE-TEST-{name}", "created_at": at(sec), **more.pop("columns", {})}
    return changed_order(columns=columns, parties={"customer": {"name": f"CLAUDE-TEST-{name}"}}, **more)


def test_search_picks_every_stage() -> None:
    partner = PartnerOrg(name="지어낸 협력사")
    db_session.add(partner)
    db_session.commit()
    ids = [_named("홍길동", 1, stage="COMPLETED"), _named("홍길동", 1, stage="CS", as_drawing_status="IN_PROGRESS"),
           _named("홍길동", 3, stage="PRODUCTION", as_drawing_status="CONFIRMED"), _named("홍길동", 4, stage=""),
           _named("홍길동", 5, stage="없는 단계", columns={"partner_org_id": partner.id})]
    _named("홍길동", 6, deleted=True)
    _named("홍길동", 7, columns={"is_erp_order": False})
    _named("김철수", 8)
    rows = _find(" 홍길동 ")
    assert [row["id"] for row in rows] == [ids[4], ids[3], ids[2], ids[1], ids[0]]
    assert [row["stage_label"] for row in rows][-2:] == ["AS 단계", "시공 완료"]
    assert [row["as_open"] for row in rows] == [False, False, False, True, False]
    assert len(_find("홍길동 지어낸")) == 5 and _find("홍길동 김철수") == []


@pytest.mark.parametrize("asked", [None, "", " 가 ", "#", "가" * 90, 12], ids=short)
def test_search_with_odd_words(asked: Any) -> None:
    _named("가나다")
    assert _find(asked) == []


def test_spaces_do_not_use_up_the_length_limit() -> None:
    number = _named("가나다", columns={"customer_name": ""})
    rows = _find(" " * 90 + "가나다")
    assert [(row["id"], row["customer"]) for row in rows] == [(number, "")]


@pytest.mark.parametrize(("code", "label"), [("완료", "시공 완료"), (" CS ", "AS 단계"), ("drawing", None), (None, "단계 모름"),
                                             ("  ", "단계 모름"), ("없는 단계", "없는 단계"), (3, "3")])
def test_stage_label(code: Any, label: str | None) -> None:
    assert new_search.stage_label(code) == old_search.stage_label(code) == (label or old_search.stage_label("DRAWING"))


def test_search_stops_at_twenty() -> None:
    made = [_named("많은 주문", number) for number in range(22)]
    assert [row["id"] for row in _find("많은")] == made[:1:-1]


def test_freelancer_sees_only_linked_orders(staff: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    for module in (old_search, new_search_reads):
        monkeypatch.setattr(module, "is_list_freelancer", lambda user: user.id == staff.sales.id)
    mine, other = _named("홍길동", 1), _named("홍길동", 2)
    db_session.add(OrderFreelancerLink(order_id=mine, user_id=staff.sales.id, relation="CREATOR", created_at=now_utc_naive()))
    db_session.commit()
    seen = {name: [row["id"] for row in _find("홍길동", SimpleNamespace(id=who.id))]
            for name, who in (("프리랜서", staff.sales), ("직원", staff.me))}
    assert seen == {"프리랜서": [mine], "직원": [other, mine]}
    assert [row["id"] for row in _find("홍길동")] == [other, mine]
