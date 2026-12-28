"""견줌 틀(``tests/support/naver_twin.py``)이 같은 것은 같다고, 다른 것은 다르다고 하는지 본다."""

from __future__ import annotations

import datetime as dt
import random
import secrets
import time
import uuid

import pytest
from sqlalchemy import text

from db import db_session
from foms.services.integrations.naver_commerce.fulfillment import dispatch_order as old_dispatch
from foms.services.integrations.naver_commerce.mapping import group_key_text
from models import ExternalOrderLink, User
from tests.support.naver_twin import (
    BRANCHES, CLIENT, DB, ORDER, QUEUE, RESULT, ROWS, WIRE, NoWire, differences, fresh, pair, same_answer)

DISPATCH = "fulfillment:dispatch_order"
SENT = {"data": {"successProductOrderIds": ["P-1"], "failProductOrderInfos": []}}


def _link(session, external_id: str = "P-1") -> ExternalOrderLink:
    """발주 확인까지 끝난 네이버 주문 한 건."""
    snapshot = {"order": {"orderId": "N-1"}, "productOrder": {"productOrderId": external_id}}
    link = ExternalOrderLink(channel="NAVER", external_id=external_id, external_order_no="N-1", sync_status="LINKED",
                             place_order_status="OK", raw_snapshot=snapshot, group_key=group_key_text(snapshot))
    session.add(link)
    session.commit()
    return link


@pytest.fixture
def link(app) -> ExternalOrderLink:
    return _link(db_session)


# ---- 같은 것은 같다 ----


@pytest.mark.parametrize("what", [(old_dispatch, old_dispatch), DISPATCH], ids=["옛것과 옛것", "옛것과 새것"])
def test_발송_처리가_같다(twin, link, what) -> None:
    seen = twin.same(what, DB, CLIENT, link_id=link.id, wire=[SENT])

    assert [call["url"].rpartition("/")[2] for call in seen.wire] == ["token", "dispatch"]
    assert "dispatched_at" in seen.text[ROWS] and list(seen.db) == ["external_order_links"]
    # 발송 처리는 스스로 commit 하지 않는다. 마지막 commit 은 부른 쪽 몫이다.
    assert seen.order[-2:] == ["함수 끝", "commit"] and seen.order[-3].startswith("네이버 POST")


def test_견준_뒤에는_새것이_남긴_모습이_보인다(twin, link) -> None:
    twin.same(DISPATCH, DB, CLIENT, link_id=link.id, wire=[SENT])

    assert link.triage_state["fulfillment"]["dispatched_at"]


def test_PostgreSQL_에서도_같다(pg_twin) -> None:
    link = _link(pg_twin.session)
    seen = pg_twin.same(DISPATCH, DB, CLIENT, link_id=link.id, wire=[SENT])

    assert "dispatched_at" in seen.text[ROWS] and link.triage_state["fulfillment"]


def test_PostgreSQL_도_출발선으로_되돌린다(pg_twin) -> None:
    """옛것이 넣은 줄과 쓴 번호가 새것에 보이면 '새 줄' 의 번호가 갈린다."""
    _link(pg_twin.session)

    def add(session) -> int:
        return _link(session, "P-2").id

    seen = pg_twin.same((add, add), DB)
    assert len(seen.db["external_order_links"]) == 1
    assert pg_twin.session.execute(text("SELECT count(*) FROM external_order_links")).scalar() == 2


def test_DB_가_필요_없는_함수는_한_줄로_견준다() -> None:
    detail = {"order": {"orderId": "N-1"}, "productOrder": {"productOrderId": "P-1", "claimStatus": "CANCEL_REQUEST"}}
    same_answer("mapping:extract_claim", detail)


def test_시각과_난수와_기다림이_흔들리지_않는다() -> None:
    def shaky() -> list:
        before = time.monotonic()
        time.sleep(3)
        return [dt.datetime.now(), time.time(), time.monotonic() - before, time.perf_counter(), random.random(), uuid.uuid4(),
                secrets.token_hex(8), random.SystemRandom().random()]

    seen = same_answer((shaky, shaky))
    assert seen.result[2] == 3 and seen.order == ["기다림 3초", "함수 끝"]


def test_DB_가_찍은_시각은_가려_적는다(twin, link) -> None:
    def stamp(session) -> None:
        session.execute(text("UPDATE external_order_links SET updated_at = CURRENT_TIMESTAMP"))

    assert "<DB 시각>" in twin.same((stamp, stamp), DB).text[ROWS]


# ---- 다른 것은 다르다 ----


def _wrong(branch: str):
    """옛 발송 처리와 한 갈래만 다른 새것."""

    def dispatch(session, client, *, link_id):
        if branch == ORDER:
            session.commit()
        if branch == WIRE:
            client._transport = _Altered(client._transport)
        answer = old_dispatch(session, client, link_id=link_id)
        if branch == QUEUE:
            from foms.services.jobs.queue import get_rq_queue

            get_rq_queue().enqueue("foms.services.jobs.tasks.없는_일", link_id)
        if branch == ROWS:
            row = session.get(ExternalOrderLink, link_id)
            row.triage_state = dict(reversed(list({**row.triage_state, "a": 1}.items())))
        return {"다른": "답"} if branch == RESULT else answer

    return dispatch


class _Altered:
    """보내는 몸에 한 칸을 더 끼운다."""

    def __init__(self, inner) -> None:
        self._inner = inner

    def request(self, method, url, **sent):
        if sent.get("json"):
            sent["json"] = {**sent["json"], "extra": 1}
        return self._inner.request(method, url, **sent)


@pytest.mark.parametrize("branch", BRANCHES)
def test_한_갈래만_틀려도_그_갈래를_짚는다(twin, link, branch) -> None:
    with pytest.raises(AssertionError) as said:
        twin.same((old_dispatch, _wrong(branch)), DB, CLIENT, link_id=link.id, wire=[SENT])

    found = {name for name in BRANCHES if f"[{name}]" in str(said.value)}
    # 대기열에 하나 더 넣거나 commit 을 하나 더 하면 일어난 차례도 달라진다.
    assert found == {branch, ORDER} if branch == QUEUE else found == {branch}


def test_JSON_의_칸_차례만_달라도_잡는다(twin, link) -> None:
    def write(names):
        def run(session, link_id):
            session.get(ExternalOrderLink, link_id).triage_state = {name: 1 for name in names}

        return run

    old, new = twin.both((write("ab"), write("ba")), DB, link.id)
    assert set(differences(old, new)) == {ROWS}


def test_오류의_종류와_글을_견준다() -> None:
    def fail(kind, words):
        def run():
            raise kind(words)

        return run

    assert same_answer((fail(ValueError, "가"), fail(ValueError, "가")), error="ValueError").error
    for other in (fail(KeyError, "가"), fail(ValueError, "나")):
        with pytest.raises(AssertionError, match=RESULT):
            same_answer((fail(ValueError, "가"), other), error="ValueError")


def test_양쪽이_똑같이_오류를_내면_그대로_넘기지_않는다(twin, link) -> None:
    with pytest.raises(AssertionError, match="FulfillmentError"):
        twin.same(DISPATCH, DB, CLIENT, link_id=link.id + 999)
    twin.same(DISPATCH, DB, CLIENT, link_id=link.id + 999, error="FulfillmentError")


def test_넣은_자료를_고친_것도_견준다() -> None:
    def quiet(data):
        return None

    def loud(data):
        data["a"] = 2

    with pytest.raises(AssertionError, match=RESULT):
        same_answer((quiet, loud), {"a": 1})


# ---- 바깥으로 나가지 않는다 ----


def test_답을_안_준_요청은_시험을_실패시킨다(twin, link) -> None:
    with pytest.raises(NoWire, match="dispatch|token"):
        twin.same(DISPATCH, DB, CLIENT, link_id=link.id)


@pytest.mark.parametrize("kind", [0, 1], ids=["옛 클라이언트", "새 클라이언트"])
def test_전송을_안_넣고_만든_클라이언트가_부르면_오류를_삼켜도_실패한다(kind) -> None:
    def call():
        client = pair("client:NaverCommerceClient")[kind]()
        try:
            client.dispatch_product_orders([{"productOrderId": "P-1", "deliveryMethod": "DIRECT_DELIVERY"}])
        except Exception:  # noqa: BLE001 - 삼키는 코드를 흉내 낸다
            return "괜찮은 척"

    with pytest.raises(NoWire, match="네이버로 나가려 했습니다"):
        same_answer((call, call))


# ---- 바꿔 끼우기 ----


def test_대기열에_넣은_일을_적는다(twin) -> None:
    from foms.services.jobs.queue import enqueue_naver_order_sync

    seen = twin.same((enqueue_naver_order_sync, enqueue_naver_order_sync))
    assert seen.queue[0][0].startswith("대기열 foms.services.jobs.tasks.")

    twin.queue_on = False
    assert twin.same((enqueue_naver_order_sync, enqueue_naver_order_sync)).queue == []


def test_바꿔_끼운_이름은_옛것과_새것이_함께_쓴다(twin, link) -> None:
    from foms.areas.naver.service import dispatch as new_home

    real = new_home.dispatch_order
    twin.watch(DISPATCH, {"가짜": True})

    def call_new() -> dict:
        return new_home.dispatch_order(1, link_id=2)

    def call_old() -> dict:
        from foms.services.integrations.naver_commerce import fulfillment

        return fulfillment.dispatch_order(1, link_id=2)

    seen = twin.same((call_old, call_new))
    assert seen.queue == [("부름 dispatch_order", (1,), {"link_id": 2})]
    assert new_home.dispatch_order is real


def test_없는_이름은_바로_알려_준다(twin) -> None:
    with pytest.raises(LookupError, match="옮긴 표"):
        twin.swap("fulfillment:없는_이름", None)


def test_쪽마다_새로_만드는_자료(twin) -> None:
    def kind(client) -> str:
        return type(client).__name__

    assert twin.same((kind, kind), fresh(lambda side: side.of("client:NaverCommerceClient")())).result


# ---- 주소 함수 ----


@pytest.fixture
def boss(app) -> int:
    user = User(username="twin", password="x", role="ADMIN", name="시험")
    db_session.add(user)
    db_session.commit()
    return user.id


def test_작업대_화면이_글자까지_같다(twin, new_pages, link, boss) -> None:
    """화면을 그리는 데 걸린 시간도 응답에 실린다. 시계가 하나라도 가면 여기서 갈린다."""
    seen = twin.same("naver_ingest:naver_ingest_triage", request={"path": "/admin/naver-ingest/triage"}, user_id=boss)
    assert seen.result.status_code == 200 and "P-1" in seen.text[RESULT]


def test_다시_읽기_단추가_대기열에_같은_일을_넣는다(twin, link, boss) -> None:
    seen = twin.same("naver_ingest:naver_ingest_refresh", link_id=link.id, user_id=boss,
                     request={"path": f"/admin/naver-ingest/{link.id}/refresh", "method": "POST"})
    assert [name for name, _args, _options in seen.queue] == ["대기열 foms.services.jobs.tasks.run_naver_refresh_task"]


def test_주소_함수가_commit_하지_않은_것은_버린다(twin, link, boss) -> None:
    from flask import g, jsonify, request, session

    def view(keep: bool):
        db_session.get(ExternalOrderLink, request.json["id"]).relation = "ADDON"
        if keep:
            db_session.commit()
        return jsonify(who=g.current_user.id, login=session["user_id"]), 201

    ask = {"path": "/x", "method": "POST", "json": {"id": link.id}}
    seen = twin.same((view, view), False, request=ask, user_id=boss)
    assert seen.result.status_code == 201 and seen.result.json == {"who": boss, "login": boss} and not seen.db
    assert twin.same((view, view), True, request=ask, user_id=boss).db["external_order_links"]
