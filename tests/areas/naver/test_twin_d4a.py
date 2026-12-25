"""처리 탭의 집 목록 · 집마다 센 상품주문 수 · 실패 줄이 옛 코드와 같은지 견준다."""

from __future__ import annotations

import copy
import random
from collections.abc import Callable
from typing import Any

import pytest

from db import db_session
from foms.areas.naver_desk.queries import work_links
from foms.areas.naver_desk.service import household_counts, work_groups
from foms.services.integrations.naver_commerce import mapping
from foms.web.admin import naver_ingest
from models import ExternalOrderLink
from tests.areas.naver import samples, shop
from tests.support.naver_twin import DB, pair

STATES = [None, None, None, None, None, "CANCEL_REQUEST", "CANCEL_DONE", "RETURN_REQUEST"]
DONE: list[dict[str, Any] | None] = [
    None, None, None, {}, {"dispatched_at": "2026-09-09T01:00:00"},
    {"canceled_at": "2026-09-09T01:00:00"},
    {"canceled_at": "2026-09-09T01:00:00", "cancel_scope": "partial"},
    {"canceled_at": "2026-09-09T01:00:00", "cancel_scope": "household"},
]
FAILED: list[dict[str, Any]] = [
    {"dispatched_at": "2026-09-08T01:00:00"},
    {"last_error": ""},
    {"last_error": "  ", "dispatched_at": "2026-09-08T01:00:00"},
    {"last_error": " 네이버가 거절 ", "last_error_at": "2026-09-09T02:00:00"},
    {"last_error": "발송 실패", "last_error_action": " Dispatch ", "last_error_at": "못 읽는 값"},
    {"last_error": "취소 거절", "last_error_action": " CANCEL "},
    {"last_error": "반품 거절", "last_error_action": "return", "last_error_at": "2026-09-08T23:00:00+00:00",
     "dispatched_at": "2026-09-08T01:00:00"},
    {"last_error": "모르는 일", "last_error_action": "other"},
]


def _fill(seed: int, houses: int, states: list[dict[str, Any] | None]) -> None:
    """집 여럿을 심는다. 한 집에 상품주문이 하나에서 넷이고, 확인 · 발주확인 · 클레임이 고루 섞인다."""
    pick = random.Random(seed)
    for number in range(houses):
        owner = samples.order(data={"items": [{"width": 1200}]} if pick.random() < 0.5 else None) \
            if pick.random() < 0.5 else None
        for item in range(pick.randint(1, 4)):
            state = pick.choice(STATES)
            one = samples.link(owner, f"N-{number}", item, state, kind=(state or "CANCEL").split("_")[0],
                               days=number * 0.5 + pick.random(), amount=pick.choice([0, 5000, 890000, None]),
                               phone=pick.choice([shop.PHONES[0], shop.PHONES[0], shop.PHONES[1]]))
            one.place_order_status = pick.choice([None, "NOT_YET", "OK", "OK"])
            one.reviewed_at = pick.choice([None, shop.days_ago(0.1)])
            one.triage_state = pick.choice([None, {"fulfillment": copy.deepcopy(pick.choice(states))}])
            if pick.random() < 0.1:
                one.external_order_no = pick.choice([None, f" N-{number} "])
            if pick.random() < 0.1:
                one.sync_status = pick.choice(["FAILED", "PENDING_REVIEW"])
    samples.link(None, "N-ELSE", 1).channel = "OTHER"  # 다른 판매처 줄은 나오지 않는다
    db_session.commit()


def _limit(monkeypatch: pytest.MonkeyPatch, name: str, value: int, *modules: Any) -> None:
    for module in (naver_ingest, *modules):
        monkeypatch.setattr(module, name, value)


def _answers(twin: Any, name: str, calls: list[Callable]) -> list[Any]:
    """여러 번 부른 답. 똑같이 오류로 끝난 것은 견준 것으로 치지 않는다."""
    got = twin.same(samples.runner(name, calls), DB).result
    assert not [one for one in got if isinstance(one, list) and one and isinstance(one[0], str)], got
    return got


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_실패_줄이_같다(twin, seed):
    _fill(seed, 25, FAILED)
    rows = _answers(twin, "naver_ingest:_failure_rows", [lambda function, session: function(session)])[0]
    assert {row["action"] for row in rows} == {"confirm", "dispatch", "cancel", "return"}
    assert {bool(row["return_sendable_count"]) for row in rows} == {True, False}


def test_실패한_집이_없거나_상한에_걸려도_같다(twin, monkeypatch):
    call = [lambda function, session: function(session)]
    assert _answers(twin, "naver_ingest:_failure_rows", call) == [[]]
    _fill(4, 20, FAILED)
    _limit(monkeypatch, "QUEUE_LINK_FETCH_LIMIT", 5, work_links)
    assert 0 < len(_answers(twin, "naver_ingest:_failure_rows", call)[0]) <= 5


def _failed(item: int, action: str, days: float) -> None:
    samples.link(None, "N-1", item, days=days).triage_state = {
        "fulfillment": {"last_error": f"{action} 실패", "last_error_action": action}}


@pytest.mark.parametrize("older, shown", [("cancel", "cancel"), ("return", "return"), ("confirm", "dispatch")])
def test_취소와_반품의_실패는_다른_실패에_가려지지_않는다(twin, older, shown):
    _failed(1, "dispatch", 1)
    _failed(2, older, 2)
    _failed(3, "confirm", 3)
    db_session.commit()
    rows = _answers(twin, "naver_ingest:_failure_rows", [lambda function, session: function(session)])[0]
    assert [row["action"] for row in rows] == [shown]


def _bare_groups(display: bool) -> list[dict[str, Any]]:
    """집 전체의 수와 상태를 붙이기 전의 집 목록."""
    rows = naver_ingest._fetch_links(db_session, ExternalOrderLink.channel == "NAVER",
                                     ExternalOrderLink.reviewed_at.is_(None), display=display)
    groups = naver_ingest._group_queue(rows, {}, truncated=False, limit=99, orders_loaded=False)
    # 대표 연결 줄이 없는 집과 연결 줄에서 찾을 수 없는 집은 목록에서 센 수를 쓴다.
    return groups + [dict(groups[0], id=None, key=("없는 집",)), dict(groups[1], id=999999, key=("모르는 집",))]


def _counted(groups: list[dict[str, Any]], **options: Any) -> Callable:
    def call(function: Callable, session: Any) -> list[dict[str, Any]]:
        made = copy.deepcopy(groups)
        assert function(session, made, **options) is None
        return made
    return call


@pytest.mark.parametrize("display", [True, False])
def test_집마다_센_수와_막힌_집이_같다(twin, display):
    _fill(5, 30, DONE)
    groups = _bare_groups(display)
    lonely = [group for group in groups if group["id"] in (None, 999999)]
    # 막힌 표시를 지워 두어야 다시 읽은 상품주문으로 막는지 보인다.
    opened = [dict(group, claim_blocking=False, canceled=False) for group in groups]
    got = _answers(twin, "naver_ingest:_attach_household_counts", [
        _counted(opened, display=display), _counted(groups, display=display),
        _counted(lonely, display=display), _counted([], display=display)])
    first = got[0]
    assert {group["claim_blocking"] for group in first} == {True, False}
    assert {group["canceled"] for group in first} == {True, False}
    assert any(group["household_count"] > group["count"] for group in first)
    assert any(group["household_place_pending"] < group["household_count"] for group in first)


def test_표시용_값까지_읽는_것이_기본이다(twin):
    _fill(5, 6, DONE)
    seen: list[bool] = []
    real = naver_ingest._fetch_links

    def watch(*args: Any, **options: Any) -> Any:
        seen.append(options["display"])
        return real(*args, **options)

    groups = _bare_groups(True)
    twin.swap("naver_ingest:_fetch_links", watch)
    _answers(twin, "naver_ingest:_attach_household_counts", [_counted(groups)])
    _answers(twin, "naver_ingest:_place_groups", [lambda function, session: function(session)])
    assert seen and all(seen)


def test_클레임을_읽지_못한_줄은_막지_않고_기록만_남긴다(twin, caplog):
    first, second = samples.link(None, "N-1", 1, "CANCEL_REQUEST"), samples.link(None, "N-2", 1, "CANCEL_REQUEST")
    db_session.commit()
    broken, groups = second.external_id, _bare_groups(True)[:2]
    for group in groups:
        group["claim_blocking"] = False
    real = mapping.extract_claim

    def fail(raw: dict[str, Any]) -> Any:
        if raw["productOrder"]["productOrderId"] == broken:
            raise KeyError("깨진 원본")
        return real(raw)

    twin.swap("mapping:extract_claim", fail)
    got = _answers(twin, "naver_ingest:_attach_household_counts", [_counted(groups)])[0]
    assert {group["id"]: group["claim_blocking"] for group in got} == {first.id: True, second.id: False}
    messages = {name: [one.getMessage() for one in caplog.records if one.filename == name]
                for name in ("naver_ingest.py", "household_counts.py")}
    assert len(messages["naver_ingest.py"]) == 1
    assert messages["naver_ingest.py"] == messages["household_counts.py"]


def _placed(**options: Any) -> Callable:
    return lambda function, session: function(session, **options)


def _placed_with_rows(display: bool, **options: Any) -> Callable:
    """이미 읽어 둔 연결 줄을 넘긴다."""
    def call(function: Callable, session: Any) -> Any:
        rows = naver_ingest._fetch_links(
            session, ExternalOrderLink.channel == "NAVER", naver_ingest._place_pending_clause(), display=display)
        return function(session, display=display, links=rows, **options)
    return call


@pytest.mark.parametrize("group_limit", [3, 500])
@pytest.mark.parametrize("link_limit", [25, 1500])
def test_발주확인이_아직인_집이_같다(twin, monkeypatch, group_limit, link_limit):
    _fill(6, 30, DONE)
    _limit(monkeypatch, "WORK_GROUP_LIMIT", group_limit, work_groups)
    _limit(monkeypatch, "QUEUE_LINK_FETCH_LIMIT", link_limit, work_groups)
    got = _answers(twin, "naver_ingest:_place_groups", [
        _placed(), _placed(display=False), _placed(orders={}), _placed(truncated=True), _placed(links=[], truncated=True),
        *[_placed_with_rows(display, truncated=cut) for display in (True, False) for cut in (None, False, True)]])
    assert got[0][0] and got[0][1] is (group_limit == 3 or link_limit == 25)
    assert got[4] == ([], False)


def test_상한과_수가_꼭_같으면_잘린_것이_아니다(twin, monkeypatch):
    for number in range(3):
        samples.link(None, f"N-{number}", 1, days=number)
    db_session.commit()
    _limit(monkeypatch, "WORK_GROUP_LIMIT", 3, work_groups)
    assert _answers(twin, "naver_ingest:_place_groups", [_placed()])[0][1] is False
    groups, cut = _answers(twin, "naver_ingest:_work_groups", [_placed()])[0]
    assert (len(groups), cut) == (3, False)


@pytest.mark.parametrize("group_limit", [4, 500])
@pytest.mark.parametrize("seed", [7, 8])
def test_처리_탭의_집_목록이_같다(twin, monkeypatch, caplog, seed, group_limit):
    _fill(seed, 30, DONE)
    _limit(monkeypatch, "WORK_GROUP_LIMIT", group_limit, work_groups)
    got = _answers(twin, "naver_ingest:_work_groups", [
        _placed(), *[_placed(display=display, sort=sort) for display in (True, False)
                     for sort in (*naver_ingest.WORKBENCH_SORTS, "모름")]])
    groups, cut = got[0]
    assert cut is (group_limit == 4)
    if group_limit == 500:
        assert {group["in_queue"] for group in groups} == {True, False}
        assert {group["claim_blocking"] for group in groups} == {True, False}
    else:
        assert len(groups) == 4
    messages = {name: [one.getMessage() for one in caplog.records if one.filename == name]
                for name in ("naver_ingest.py", "work_groups.py")}
    assert bool(messages["naver_ingest.py"]) is cut
    assert messages["naver_ingest.py"] == messages["work_groups.py"]


def test_연결_줄_상한에_걸리면_잘렸다고_알린다(twin, monkeypatch):
    _fill(9, 20, DONE)
    _limit(monkeypatch, "QUEUE_LINK_FETCH_LIMIT", 12, work_groups)
    assert _answers(twin, "naver_ingest:_work_groups", [_placed()])[0][1] is True


def test_확인할_집만으로_상한을_넘어도_잘렸다고_알린다(twin, monkeypatch):
    """발주확인이 끝난 집은 확인할 집에만 있어, 합친 뒤에 잘라야 넘친 것을 안다."""
    for number in range(4):
        samples.link(None, f"N-{number}", 1, days=number).place_order_status = "OK"
    db_session.commit()
    _limit(monkeypatch, "WORK_GROUP_LIMIT", 3, work_groups)
    assert _answers(twin, "naver_ingest:_place_groups", [_placed()])[0] == ([], False)
    groups, cut = _answers(twin, "naver_ingest:_work_groups", [_placed()])[0]
    assert (len(groups), cut) == (3, True)


def test_한쪽만_발주확인이_아직이어도_아직으로_합친다():
    """확인할 집의 값을 쓰되, 발주확인이 아직인지는 어느 한쪽이라도 참이면 참이다."""
    queue = [{"key": "가", "place_pending": False, "count": 1}, {"key": "나", "place_pending": True, "count": 1}]
    place = [{"key": "다", "place_pending": True, "count": 5}, {"key": "가", "place_pending": True, "count": 9},
             {"key": "나", "place_pending": False, "count": 9}]
    assert work_groups._merge_groups(queue, place) == [
        {"key": "가", "place_pending": True, "count": 1, "in_queue": True},
        {"key": "나", "place_pending": True, "count": 1, "in_queue": True},
        {"key": "다", "place_pending": True, "count": 5, "in_queue": False}]
    assert "in_queue" not in queue[0] and queue[0]["place_pending"] is False


def test_견주는_함수가_정말_새_파일의_것이다():
    for name, module in (("_attach_household_counts", household_counts), ("_work_groups", work_groups),
                         ("_place_groups", work_groups)):
        assert pair(f"naver_ingest:{name}")[1] .__module__ == module.__name__
