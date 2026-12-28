"""한 집의 상품주문 세기 · 옛 네이버 주문 · 휴지통 칸이 옛 코드와 같은지 견준다."""

from __future__ import annotations

import random
from collections.abc import Callable
from typing import Any

import pytest

from db import db_session
from foms.areas.naver.service import watermark
from foms.areas.naver_desk.queries.links import fetch_links
from foms.areas.naver_desk.service import household_counts, pane_views, siblings
from foms.core.settings import write_setting
from models import ExternalOrderLink
from tests.areas.naver import samples, shop
from tests.support.naver_twin import DB, pair

CLAIMS = [None, None, None, "CANCEL_REQUEST", "CANCEL_DONE", "CANCEL_REJECT", "RETURN_REQUEST"]
DONE: list[Any] = [
    None, {}, {"fulfillment": None}, {"fulfillment": {"place_confirmed_at": "2026-09-08T01:00:00"}},
    {"fulfillment": {"dispatched_at": "2026-09-09T01:00:00"}}, {"fulfillment": {"dispatched_at": "2026-09-09T01:00:00"}},
    {"fulfillment": {"canceled_at": "2026-09-09T01:00:00"}},
    {"fulfillment": {"canceled_at": "2026-09-09T01:00:00", "cancel_scope": "household"}},
    {"fulfillment": {"canceled_at": "2026-09-09T01:00:00", "cancel_scope": "partial"}}]


def _answers(twin: Any, name: str, calls: list[Callable]) -> list[Any]:
    """여러 번 부른 답. 똑같이 오류로 끝난 것은 견준 것으로 치지 않는다."""
    got = twin.same(samples.runner(name, calls), DB).result
    assert not [one for one in got if isinstance(one, list) and one and isinstance(one[0], str)], got
    return got


def _fill_houses(seed: int, houses: int = 40) -> set[str]:
    """집마다 상품주문을 하나에서 셋 심는다. 붙은 주문 · 발주확인 · 발송 · 취소가 고루 섞인다."""
    pick = random.Random(seed)
    owners = [samples.order() for _ in range(6)]
    for number in range(houses):
        for item in range(pick.randint(1, 3)):
            state = pick.choice(CLAIMS)
            one = samples.link(pick.choice([None, *owners]), f"N-{number}", item, state,
                               kind=(state or "CANCEL").split("_")[0],
                               phone=pick.choice([shop.PHONES[0], shop.PHONES[0], shop.PHONES[1]]))
            one.place_order_status = pick.choice([None, "NOT_YET", "OK", "OK"])
            one.triage_state = pick.choice(DONE)
    samples.link(None, " N-1 ", 9)  # 주문번호에 공백이 붙은 줄은 찾은 줄에 들지 않는다
    samples.link(None, "N-1", 8).channel = "OTHER"
    db_session.commit()
    return {f"N-{number}" for number in range(houses)}


def _index(order_nos: set[str], *, display: bool, loaded: Any = None) -> Callable:
    """``loaded`` 를 주면 그 조건에 맞는 줄을 먼저 읽어 넘긴다."""
    def call(function: Callable, session: Any) -> dict[str, Any]:
        rows = None if loaded is None else fetch_links(
            session, ExternalOrderLink.channel == "NAVER", loaded, display=display)
        index = function(session, order_nos, display=display, loaded=rows)
        return {name: getattr(index, name) for name in type(index).__slots__}
    return call


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_집마다_센_수와_상태가_같다(twin, seed):
    order_nos = _fill_houses(seed)
    waiting, nothing = ExternalOrderLink.order_id.is_(None), ExternalOrderLink.id < 0
    got = _answers(twin, "naver_ingest:_build_sibling_index", [
        _index(order_nos, display=display, loaded=loaded)
        for display in (True, False) for loaded in (None, waiting, nothing, ExternalOrderLink.id > 0)])
    first = got[0]
    assert all(one == first for one in got)
    houses = set(first["counts"])
    for name in ("pending_counts", "blocking", "canceled", "confirmed_claim_blocked", "dispatched_all",
                 "order_id_by_key"):
        assert set() < set(first[name]) < houses, name
    assert first["confirmed_claim_blocked"] < first["blocking"]
    assert sum(first["counts"].values()) > len(houses)


def test_찾을_주문번호가_없으면_빈_것이_같다(twin):
    _fill_houses(1, 3)
    empty, unknown = _answers(twin, "naver_ingest:_build_sibling_index", [
        _index(set(), display=True), _index({"없는 번호"}, display=True)])
    assert (empty["axes_ready"], unknown["axes_ready"]) == (False, True)
    assert not empty["counts"] and not unknown["counts"]


def test_일부만_보낸_집은_다_보낸_것이_아니고_주문_번호는_작은_것이다(twin):
    small, large = samples.order(), samples.order()
    for order_no, second in (("N-1", None), ("N-2", {"fulfillment": {"dispatched_at": "2026-09-09T01:00:00"}})):
        for item, (owner, done) in enumerate([(large, DONE[4]), (small, second), (large, DONE[4])]):
            samples.link(owner, order_no, item).triage_state = done
    db_session.commit()
    index = _answers(twin, "naver_ingest:_build_sibling_index", [_index({"N-1", "N-2"}, display=True)])[0]
    assert [key[0] for key in index["dispatched_all"]] == ["N-2"]
    assert set(index["order_id_by_key"].values()) == {small.id}


def _origin(link_id: int | None, household: Any = None) -> Callable:
    return lambda function, session: function(
        session, session.get(ExternalOrderLink, link_id) if link_id else None, household)


def _origins(twin: Any, app: Any, *calls: Callable) -> list[dict[str, Any]]:
    # 옛 함수는 요청 안에서만 주소를 만들 수 있다.
    with app.test_request_context("/admin/naver-ingest/triage"):
        return _answers(twin, "naver_ingest:_origin_view", list(calls))


def test_옛_네이버_주문의_사실과_주소가_같다(twin, app):
    owner, settled, bare = samples.order(), samples.order(), samples.order()
    old = [samples.link(owner, "N-1", 1, days=9), samples.link(owner, "N-1", 2, days=9)]
    old[0].triage_state = {"refresh": {"read_at": "2026-09-08T04:18:00"}}
    samples.link(owner, "N-2", 1, "CANCEL_DONE", days=8)
    new = [samples.link(owner, "N-3", item, relation="REPAY") for item in (1, 2)]
    samples.link(settled, "N-4", 1, "RETURN_DONE", kind="RETURN", days=8)
    done = samples.link(settled, "N-5", 1, relation="REPAY")
    lonely, loose = samples.link(bare, "N-6", 1), samples.link(None, "N-7", 1)
    db_session.commit()
    house = {"link_ids": [row.id for row in new]}
    got = _origins(twin, app, _origin(new[0].id, house), _origin(new[0].id), _origin(old[0].id, {"link_ids": None}),
                   _origin(done.id), _origin(lonely.id), _origin(loose.id), _origin(None))
    alive = got[0]["alive_rows"]
    assert alive and [row["pane_url"] for row in alive] == [
        f"/admin/naver-ingest/triage?link_id={row['link_id']}" for row in alive]
    assert got[0]["sweep"] == {}
    assert got[4]["sweep"] == {"last_error": "", "last_run_at": ""}
    assert got[5] == got[6] and got[5]["link_count"] == 0 and got[5]["sweep"] == {}


@pytest.mark.parametrize("state, shown", [
    ({"last_error": "가" * 300, "last_run_at": "2026-09-09T01:00:00+00:00"},
     {"last_error": "가" * 200, "last_run_at": "2026-09-09 10:00"}),
    ({"last_error": None, "last_run_at": "못 읽는 값"}, {"last_error": "", "last_run_at": "못 읽는 값"})])
def test_옛_주문이_없으면_마지막_수집_상태를_함께_준다(twin, app, state, shown):
    only = samples.link(samples.order(), "N-1", 1)
    write_setting(db_session, watermark.SETTING_KEY, state)
    db_session.commit()
    assert _origins(twin, app, _origin(only.id))[0]["sweep"] == shown


@pytest.mark.parametrize("error", [ValueError, TypeError, AttributeError])
def test_수집_상태를_읽지_못해도_옆_창은_열린다(twin, app, caplog, error):
    only = samples.link(samples.order(), "N-1", 1)
    db_session.commit()

    def fail(_session: Any) -> Any:
        raise error("깨진 값")

    twin.swap("watermark:read_state", fail)
    assert _origins(twin, app, _origin(only.id))[0]["sweep"] == {}
    messages = {name: [one.getMessage() for one in caplog.records if one.filename == name]
                for name in ("naver_ingest.py", "pane_views.py")}
    assert len(messages["naver_ingest.py"]) == 1
    assert messages["naver_ingest.py"] == messages["pane_views.py"]


@pytest.mark.parametrize("role", ["ADMIN", "MANAGER", "STAFF", ""])
def test_휴지통_칸의_단추를_역할마다_똑같이_막는다(twin, role):
    received, measured = samples.order("RECEIVED"), samples.order("MEASURE")
    alive, trashed = samples.order("RECEIVED"), samples.order("RECEIVED", trashed=True)
    ids = [samples.link(owner, f"N-{number}", 1, state).id for number, (owner, state) in enumerate([
        (received, "CANCEL_DONE"), (measured, "CANCEL_DONE"), (alive, None), (trashed, "CANCEL_DONE"), (None, None)])]
    db_session.commit()
    twin.swap("naver_ingest:_request_role", lambda: role)
    old, new = pair("naver_ingest:_ghost_discard_view")

    def run(function: Callable, **options: Any) -> Callable:
        return lambda session: [function(session, session.get(ExternalOrderLink, one) if one else None, **options)
                                for one in (*ids, None)]

    got = twin.same((run(old), run(new, role=role)), DB).result
    assert [one["can_discard"] for one in got] == [True, role == "ADMIN", False, False, False, False]
    assert ("관리자만" in got[1]["discard_block"]) is (role != "ADMIN")


def test_옆_창에_연_집의_다른_상품주문은_옛_주문으로_세지_않는다(twin, app):
    owner = samples.order()
    first, second = (samples.link(owner, "N-1", item) for item in (1, 2))
    other = samples.link(owner, "N-2", 1, days=8)
    db_session.commit()
    house, whole = {"link_ids": [first.id, second.id]}, {"link_ids": [first.id, second.id, other.id]}
    got = _origins(twin, app, _origin(first.id, house), _origin(first.id), _origin(first.id, whole))
    assert [sorted(row["link_id"] for row in one["alive_rows"]) for one in got] == [
        [other.id], sorted([second.id, other.id]), []]


def test_휴지통을_막는_글이_지금_연_집에_따라_똑같이_달라진다(twin):
    owner = samples.order("RECEIVED")
    ids = [samples.link(owner, "N-1", 1, "CANCEL_DONE").id, samples.link(owner, "N-2", 1).id]
    db_session.commit()
    twin.swap("naver_ingest:_request_role", lambda: "ADMIN")
    old, new = pair("naver_ingest:_ghost_discard_view")

    def run(function: Callable, **options: Any) -> Callable:
        return lambda session: [function(session, session.get(ExternalOrderLink, one), **options) for one in ids]

    canceled, alive = twin.same((run(old), run(new, role="ADMIN")), DB).result
    assert not canceled["can_discard"] and not alive["can_discard"]
    assert canceled["discard_block"] and alive["discard_block"]
    assert canceled["discard_block"] != alive["discard_block"]


def test_주문번호가_없는_집은_목록에서_센_수를_그대로_쓴다(twin):
    ids = [samples.link(None, order_no, 1).id for order_no in ("", " ")]
    db_session.commit()

    def count(function: Callable, session: Any) -> list[dict[str, Any]]:
        groups = [{"id": one, "key": ("", str(one)), "count": 2, "place_pending_count": 1} for one in ids]
        function(session, groups)
        return groups

    got = _answers(twin, "naver_ingest:_attach_household_counts", [count])[0]
    assert [(one["household_count"], one["household_place_pending"]) for one in got] == [(2, 1), (2, 1)]
    assert not any("household_dispatched" in one or "canceled" in one for one in got)


def test_주문번호가_없으면_연결_줄을_더_읽지_않는다(twin, monkeypatch):
    only = samples.link(None, "", 1)
    db_session.commit()
    monkeypatch.setattr(household_counts, "fetch_links", lambda *_args, **_options: pytest.fail("읽지 않아야 한다"))
    index = household_counts._index_of_groups(db_session, [{"id": only.id}], display=True)
    assert not index.counts and not index.axes_ready


def test_견주는_함수가_정말_새_파일의_것이다():
    for name, module in (("_build_sibling_index", siblings), ("_origin_view", pane_views),
                         ("_ghost_discard_view", pane_views)):
        assert pair(f"naver_ingest:{name}")[1] is getattr(module, name.lstrip("_"))
