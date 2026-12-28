"""주문 만들기 · 확인 완료 · 다시 읽기 · 한꺼번에 발송 주소가 옛 코드와 같은지 견준다."""

from __future__ import annotations

from typing import Any
from urllib.parse import urlencode

import pytest

from db import db_session
from foms.areas.naver.service.constants import ACTOR_USERNAME, OWNER_USERNAME
from foms.areas.naver_act.service.refresh_queue import QUEUE_DOWN
from models import ExternalOrderLink, OrderScheduleDate, User
from tests.areas.naver import samples

TODAY = "2026-09-15"  # 견주는 동안 멈춰 있는 날
REFRESH = "foms.services.jobs.queue:enqueue_naver_refresh"
DISPATCH = "foms.services.jobs.queue:enqueue_naver_fulfillment"


def _user(username: str, role: str = "ADMIN", team: str = "CS") -> int:
    user = User(username=username, password="x", role=role, team=team, name="홍길동", is_active=True)
    db_session.add(user)
    db_session.commit()
    return user.id


@pytest.fixture
def boss(app, monkeypatch) -> int:
    monkeypatch.setenv("FOMS_NAVER_WORKBENCH_ENABLED", "1")
    monkeypatch.setenv("FOMS_NAVER_WORKBENCH_COHORT", "all")
    monkeypatch.setenv("FOMS_NAVER_BULK_DISPATCH_ENABLED", "1")
    return _user("twin")


def _ask(twin, name: str, user_id: int, *, query: dict[str, str] | None = None, **path: int) -> Any:
    """주소 함수 하나를 옛 코드와 새 코드로 부른다."""
    ask = {"path": "/twin?" + urlencode(query), "method": "GET"} if query is not None else {"path": "/twin", "method": "POST"}
    return twin.same(f"naver_ingest:{name}", **path, request=ask, user_id=user_id)


# ------------------------------------------------------------------ 주문 만들기

@pytest.fixture
def accounts(boss) -> None:
    _user(ACTOR_USERNAME, "MANAGER")
    _user(OWNER_USERNAME, "STAFF", "SALES")


def test_주문_만들기를_두_번_눌러도_주문은_하나다(twin, boss, accounts):
    link_id = samples.link(None, "N-1", 1).id
    samples.link(None, "N-1", 2)
    first = _ask(twin, "naver_ingest_create_order", boss, link_id=link_id)
    assert first.result.json["data"]["created"] is True
    assert len(first.db["orders"]) == 1 and len(first.db["external_order_links"]) == 2

    again = _ask(twin, "naver_ingest_create_order", boss, link_id=link_id)
    assert again.result.json["data"] == {**first.result.json["data"], "created": False}
    assert set(again.db) <= {"security_logs"}  # 누른 기록만 남는다


def test_수집_계정이_없으면_주문을_만들지_않고_까닭을_답한다(twin, boss):
    seen = _ask(twin, "naver_ingest_create_order", boss, link_id=samples.link(None, "N-1", 1).id)
    assert seen.result.status_code == 400 and ACTOR_USERNAME in seen.result.json["error"] and not seen.db


@pytest.mark.parametrize("known", [True, False], ids=["만들 수 없는 주문", "뜻밖의 오류"])
def test_주문을_만들다_막히면_저장과_되돌리기가_같다(twin, boss, accounts, monkeypatch, known):
    """만들 수 없는 주문은 그때까지 적은 까닭을 저장하고, 뜻밖의 오류는 모두 되돌린다."""
    from foms.areas.naver.service import promotion as new
    from foms.areas.naver_act.routes import create
    from foms.services.integrations.naver_commerce import promotion as old

    link_id = samples.link(None, "N-1", 1).id

    def fail_in(module: Any) -> Any:
        def fail(session: Any, *, link_id: int, **_given: Any) -> None:
            session.get(ExternalOrderLink, link_id).failure_reason = "주소가 비었습니다"
            session.flush()
            raise module.PromotionError("주소가 비었습니다") if known else RuntimeError("끊김")
        return fail

    # 옛 코드와 새 코드가 잡는 오류의 클래스가 서로 달라 쪽마다 제 것을 낸다.
    monkeypatch.setattr(create, "promote_link_to_order", fail_in(new))
    monkeypatch.setattr(old, "promote_link_to_order", fail_in(old))
    seen = _ask(twin, "naver_ingest_create_order", boss, link_id=link_id)
    assert seen.result.status_code == 400
    assert ("external_order_links" in seen.db) is known


@pytest.mark.parametrize("case", ["처음", "이미 확인함", "다른 판매처"])
def test_확인_완료를_누른_기록이_같다(twin, boss, case):
    link = samples.link(None, "N-1", 1)
    if case == "이미 확인함":
        link.reviewed_at, link.reviewed_by_user_id = samples.days_ago(3), _user("other")
    if case == "다른 판매처":
        link.channel = "OTHER"
    seen = _ask(twin, "naver_ingest_mark_reviewed", boss, link_id=link.id)
    assert seen.result.status_code == (404 if case == "다른 판매처" else 200)
    assert ("external_order_links" in seen.db) is (case == "처음")


# ------------------------------------------------------------------ 다시 읽기

def _only(*good: int) -> Any:
    """고른 줄만 대기열에 들어가는 가짜."""
    return lambda link_id, *_rest: link_id in good


def test_한_집_다시_읽기는_대기열이_막히면_거절한다(twin, boss):
    link_id = samples.link(None, "N-1", 1).id
    twin.watch(REFRESH, False)
    seen = _ask(twin, "naver_ingest_refresh", boss, link_id=link_id)
    assert seen.result.status_code == 503 and seen.result.json["error"] == QUEUE_DOWN
    assert [args for _name, args, _options in seen.queue] == [(link_id, boss)] and not seen.db


def test_한_집_다시_읽기의_답이_같다(twin, boss):
    link = samples.link(None, "N-1", 1)
    link.triage_state = {"fulfillment": {"last_error": "네이버가 거절", "last_error_at": "2026-09-14T02:00:00"}}
    seen = _ask(twin, "naver_ingest_refresh", boss, link_id=link.id)
    assert seen.result.status_code == 200 and seen.result.json["data"]["err_at"]
    assert _ask(twin, "naver_ingest_refresh", boss, link_id=99999).result.status_code == 404


def _many(name: str) -> list[int]:
    """다시 읽을 집 셋. 정리 안 된 옛 주문이면 재결제가 뒤에 붙은 집이다."""
    if name == "naver_ingest_refresh_all":
        return [samples.link(None, f"N-{number}", 1, days=number).id for number in (1, 2, 3)]
    found = []
    for number in (1, 2, 3):
        owner = samples.order()
        found.append(samples.link(owner, f"N-{number}", 1, days=5).id)
        samples.link(owner, f"R-{number}", 1, relation="REPAY", days=1)
    return found


@pytest.mark.parametrize("name", ["naver_ingest_refresh_all", "naver_ingest_origin_cleanup_refresh"])
@pytest.mark.parametrize("queued", [3, 1, 0], ids=["모두 들어감", "하나만 들어감", "하나도 못 넣음"])
def test_여러_집_다시_읽기가_넣은_수와_못_넣은_수가_같다(twin, boss, name, queued):
    link_ids = _many(name)
    twin.watch(REFRESH, _only(*link_ids[:queued]))
    seen = _ask(twin, name, boss)
    assert sorted(args for _name, args, _options in seen.queue) == [(link_id, boss) for link_id in link_ids]
    if not queued:
        assert seen.result.status_code == 503 and seen.result.json["error"] == QUEUE_DOWN and not seen.db
        return
    data = seen.result.json["data"]
    assert (data["count"], data["queued"], data["failed"]) == (3, queued, 3 - queued)
    assert sorted(data["link_ids"]) == link_ids[:queued] and len(seen.db["security_logs"]) == 1


@pytest.mark.parametrize("name", ["naver_ingest_refresh_all", "naver_ingest_origin_cleanup_refresh"])
def test_다시_읽을_집이_없으면_대기열을_부르지_않는다(twin, boss, name):
    seen = _ask(twin, name, boss)
    assert seen.result.json["data"]["link_ids"] == [] and not seen.queue and not seen.db


@pytest.mark.parametrize("limit, cut", [(2, True), (3, False)])
def test_한도를_넘을_때만_잘렸다고_답한다(twin, boss, monkeypatch, limit, cut):
    from foms.areas.naver_act.routes import refresh_all
    from foms.services.integrations.naver_commerce import claim_watch

    for module in (claim_watch, refresh_all):
        monkeypatch.setattr(module, "REFRESH_ALL_LIMIT", limit)
    _many("naver_ingest_refresh_all")
    assert _ask(twin, "naver_ingest_refresh_all", boss).result.json["data"]["truncated"] is cut


# ------------------------------------------------------------------ 다시 읽기 진행

SINCE = "2026-09-14T00:00:00"


@pytest.fixture
def houses(boss) -> list[int]:
    """다 읽힌 집, 둘 가운데 하나만 읽힌 집, 아직 안 읽힌 집의 첫 줄 번호."""
    made = []
    for order_no, stamps in (("N-1", ["2026-09-14T01:00:00", SINCE]), ("N-2", ["2026-09-14T01:00:00", None]),
                             ("N-3", ["2026-09-13T23:59:59"])):
        links = [samples.link(None, order_no, item) for item in range(len(stamps))]
        for link, stamp in zip(links, stamps):
            link.triage_state = {"claim_sync": {"refreshed_at": stamp}} if stamp else None
        made.append(links[0].id)
    db_session.commit()
    return made


@pytest.mark.parametrize("since", [SINCE, SINCE + "+09:00", f" {SINCE} "])
def test_집마다_다시_읽힌_것을_센다(twin, boss, houses, since):
    ids = " , ".join(map(str, [*houses, houses[0], "x", 99999]))
    seen = _ask(twin, "naver_ingest_refresh_progress", boss, query={"link_ids": ids, "since": since})
    assert seen.result.json == {"success": True, "data": {"total": 3, "done": 1, "pending": 2}, "error": None}


def test_없는_번호와_한도를_넘는_번호는_세지_않는다(twin, boss, houses):
    from foms.areas.naver_desk.service.state import PROGRESS_LINK_ID_LIMIT

    unknown = [str(90000 + number) for number in range(PROGRESS_LINK_ID_LIMIT - 1)]
    for ids, total in ((unknown, 0), ([*unknown, str(houses[0]), str(houses[1])], 1)):
        seen = _ask(twin, "naver_ingest_refresh_progress", boss, query={"link_ids": ",".join(ids), "since": SINCE})
        assert seen.result.json["data"]["total"] == total


@pytest.mark.parametrize("query, status", [
    ({"link_ids": "1", "since": "어제"}, 400), ({"link_ids": "가", "since": SINCE}, 400), ({"link_ids": "1"}, 400), ({"since": SINCE}, 400)])
def test_진행을_잘못_물으면_거절한다(twin, boss, query, status):
    assert _ask(twin, "naver_ingest_refresh_progress", boss, query=query).result.status_code == status


@pytest.mark.parametrize("name", ["naver_ingest_refresh_progress", "naver_ingest_refresh_running"])
def test_작업대가_꺼져_있으면_진행을_알려_주지_않는다(twin, boss, monkeypatch, name):
    monkeypatch.setenv("FOMS_NAVER_WORKBENCH_ENABLED", "0")
    seen = _ask(twin, name, boss, query={"link_ids": "1", "since": SINCE})
    assert seen.result.status_code == 404


# ------------------------------------------------------------------ 한꺼번에 발송

@pytest.fixture
def measured(boss) -> list[int]:
    """오늘 실측이 잡힌 네이버 주문 셋."""
    link_ids = []
    for number in (1, 2, 3):
        owner = samples.order("MEASURE", data={"schedule": {"measurement": {"date": TODAY}}})
        owner.is_erp_order, owner.measurement_date, owner.erp_measurement_date = True, TODAY, TODAY
        db_session.add(OrderScheduleDate(order_id=owner.id, kind="measurement", date=TODAY, source="beta_schedule"))
        link = samples.link(owner, f"N-{number}", 1)
        link.place_order_status = "OK"
        link.raw_snapshot = {**link.raw_snapshot, "productOrder": {
            **link.raw_snapshot["productOrder"], "placeOrderStatus": "OK"}}
        link_ids.append(link.id)
    db_session.commit()
    return link_ids


@pytest.mark.parametrize("queued", [3, 2, 0], ids=["모두 들어감", "하나를 못 넣음", "하나도 못 넣음"])
def test_한꺼번에_발송이_집마다_한_번씩_대기열에_넣는다(twin, boss, measured, queued):
    twin.watch(DISPATCH, _only(*measured[:queued]))
    seen = _ask(twin, "naver_ingest_bulk_dispatch", boss)
    assert [args for _name, args, _options in seen.queue] == [(link_id, "dispatch", boss) for link_id in measured]
    assert seen.result.status_code == (200 if queued else 503)
    if queued:
        data = seen.result.json["data"]
        assert (data["sent"], data["total"], data["failed"]) == (measured[:queued], 3, 3 - queued)


def test_한꺼번에_발송이_한도에서_잘리면_그렇게_답한다(twin, boss, measured, monkeypatch):
    from foms.areas.naver.service import dispatch_preview
    from foms.areas.naver_act.routes import bulk_dispatch as new
    from foms.services.integrations.naver_commerce import bulk_dispatch as old

    for module in (old, dispatch_preview, new):
        monkeypatch.setattr(module, "BULK_DISPATCH_LIMIT", 2)
    seen = _ask(twin, "naver_ingest_bulk_dispatch", boss)
    data = seen.result.json["data"]
    assert (data["sent"], data["truncated"], data["limit"]) == (measured[:2], True, 2)


def test_한꺼번에_발송이_꺼져_있으면_대기열을_부르지_않는다(twin, boss, measured, monkeypatch):
    monkeypatch.setenv("FOMS_NAVER_BULK_DISPATCH_ENABLED", "0")
    seen = _ask(twin, "naver_ingest_bulk_dispatch", boss)
    assert seen.result.status_code == 404 and not seen.queue and not seen.db


def test_오늘_보낼_집이_없으면_없다고_답한다(twin, boss):
    seen = _ask(twin, "naver_ingest_bulk_dispatch", boss)
    assert seen.result.status_code == 200 and seen.result.json["data"]["total"] == 0
    assert not seen.queue and not seen.db
