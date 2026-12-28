"""취소 · 반품 · 반품 거부 · 승인 주소가 옛 코드와 같은지 견준다."""

from __future__ import annotations

from typing import Any

import pytest

from db import db_session
from foms.areas.naver.service.return_reject import RETURN_REJECT_REASON_MAX
from foms.areas.naver_act.service.claim_send import SEND_FAILED
from models import User
from tests.areas.naver import samples

QUEUE = "foms.services.jobs.queue:enqueue_naver_"
#: 주소 함수 → 대기열에 넣는 일.
JOBS = {
    "naver_ingest_cancel": "cancel",
    "naver_ingest_return": "return",
    "naver_ingest_return_reject": "return_reject",
    "naver_ingest_cancel_approve": "cancel_approve",
    "naver_ingest_return_approve": "return_approve",
}
WITH_ITEMS = ["naver_ingest_cancel", "naver_ingest_return"]
#: 주소마다 받아들여지는 요청.
GOOD = {
    "naver_ingest_cancel": {"reason": "INTENT_CHANGED"},
    "naver_ingest_return": {"reason": "INTENT_CHANGED"},
    "naver_ingest_return_reject": {"reason": "이미 만들어서 돌려받을 수 없습니다."},
}
#: 고객의 요청에 답하는 주소 → 따로 끄는 스위치.
SWITCHES = {
    "naver_ingest_return_reject": "RETURN_REJECT",
    "naver_ingest_cancel_approve": "CANCEL_APPROVE",
    "naver_ingest_return_approve": "RETURN_APPROVE",
}


@pytest.fixture
def boss(app, twin, monkeypatch) -> int:
    for name in ("WORKBENCH", "PARTIAL_CLAIM"):
        monkeypatch.setenv(f"FOMS_NAVER_{name}_COHORT", "all")
    for name in ("WORKBENCH", "PARTIAL_CLAIM", *SWITCHES.values()):
        monkeypatch.setenv(f"FOMS_NAVER_{name}_ENABLED", "1")
    for job in JOBS.values():
        twin.watch(QUEUE + job, True)
    user = User(username="twin", password="x", role="ADMIN", team="CS", name="홍길동", is_active=True)
    db_session.add(user)
    db_session.commit()
    return user.id


@pytest.fixture
def house(boss) -> int:
    """우리 주문에 붙은 상품 둘짜리 집. 마지막 오류와 다시 읽은 시각이 남아 있다."""
    owner = samples.order()
    link = samples.link(owner, "N-1", 1)
    samples.link(owner, "N-1", 2)
    link.triage_state = {
        "fulfillment": {"last_error": "네이버가 거절", "last_error_at": "2026-09-14T02:00:00"},
        "claim_sync": {"refreshed_at": "2026-09-14T03:00:00"}}
    db_session.commit()
    return link.id


def _ask(twin, name: str, user_id: int, link_id: int, body: Any = None) -> Any:
    """주소 함수 하나를 옛 코드와 새 코드로 부른다. 몸을 안 주면 받아들여지는 요청을 보낸다."""
    sent = GOOD.get(name, {}) if body is None else body
    return twin.same(f"naver_ingest:{name}", link_id=link_id, user_id=user_id,
                     request={"path": "/twin", "method": "POST", "json": sent})


def _sent(seen: Any) -> list[tuple[tuple, dict]]:
    return [(args, options) for _name, args, options in seen.queue]


@pytest.mark.parametrize("name", JOBS)
def test_보낸_일과_답과_기록이_같다(twin, boss, house, name):
    seen = _ask(twin, name, boss, house)
    assert [called for called, _args, _options in seen.queue] == [f"부름 enqueue_naver_{JOBS[name]}"]
    data = seen.result.json["data"]
    assert seen.result.status_code == 200 and data["queued"] is True
    assert data["rev"] and data["err_at"] and data["sync_at"]
    assert len(seen.db["security_logs"]) == 1
    # 거부와 승인만 주문 이력에도 남는다.
    assert len(seen.db.get("order_events", [])) == (1 if name in SWITCHES else 0)


@pytest.mark.parametrize("name", JOBS)
def test_두_번_누르면_두_번_다_보낸다(twin, boss, house, name):
    first, again = _ask(twin, name, boss, house), _ask(twin, name, boss, house)
    assert _sent(again) == _sent(first) and again.result.json == first.result.json


@pytest.mark.parametrize("name", JOBS)
def test_대기열이_막히면_아무것도_남기지_않고_거절한다(twin, boss, house, name):
    twin.watch(QUEUE + JOBS[name], False)
    seen = _ask(twin, name, boss, house)
    assert seen.result.status_code == 503 and seen.result.json["error"] == SEND_FAILED
    assert len(seen.queue) == 1 and not seen.db


@pytest.mark.parametrize("name", JOBS)
def test_작업대가_꺼져_있으면_보내지_않는다(twin, boss, house, monkeypatch, name):
    monkeypatch.setenv("FOMS_NAVER_WORKBENCH_ENABLED", "0")
    for body in (None, {}):
        seen = _ask(twin, name, boss, house, body)
        assert seen.result.status_code == 403 and not seen.queue and not seen.db


@pytest.mark.parametrize("off", SWITCHES)
@pytest.mark.parametrize("name", SWITCHES)
def test_스위치는_제_주소만_닫는다(twin, boss, house, monkeypatch, name, off):
    monkeypatch.setenv(f"FOMS_NAVER_{SWITCHES[off]}_ENABLED", "0")
    seen = _ask(twin, name, boss, house)
    assert seen.result.status_code == (403 if name == off else 200)
    assert len(seen.queue) == (0 if name == off else 1)


@pytest.mark.parametrize("name", WITH_ITEMS)
@pytest.mark.parametrize("body, status", [
    ({}, 400), ({"reason": "NOPE"}, 400), ({"reason": 7}, 400), ({"reason": " intent_changed ", "detail": f" {'가' * 501} "}, 200),
    ({"reason": "INTENT_CHANGED", "detail": "  "}, 200), ({"reason": "INTENT_CHANGED", "product_order_ids": []}, 400),
    ({"reason": "INTENT_CHANGED", "product_order_ids": ["P-N-1-2"]}, 200),
    ({"reason": "INTENT_CHANGED", "product_order_ids": ["P-N-1-2", "P-N-1-1"]}, 200),
    ({"reason": "INTENT_CHANGED", "product_order_ids": ["P-N-1-2", "P-N-9-9"]}, 400)])
def test_사유와_고른_상품을_똑같이_읽는다(twin, boss, house, name, body, status):
    seen = _ask(twin, name, boss, house, body)
    assert seen.result.status_code == status and len(seen.queue) == (status == 200)
    for args, options in _sent(seen):
        assert args[1] == "INTENT_CHANGED" and args[2] == (body.get("detail", "").strip()[:500] or None)
        assert options.get("product_order_ids") == body.get("product_order_ids")
        assert ("product_order_ids" in options) is ("product_order_ids" in body)


@pytest.mark.parametrize("name", WITH_ITEMS)
def test_일부만_고르는_기능이_꺼져_있으면_집_전체만_받는다(twin, boss, house, monkeypatch, name):
    monkeypatch.setenv("FOMS_NAVER_PARTIAL_CLAIM_ENABLED", "0")
    chosen = {**GOOD[name], "product_order_ids": ["P-N-1-2"]}
    assert _ask(twin, name, boss, house, chosen).result.status_code == 403
    assert _ask(twin, name, boss, house).result.status_code == 200


@pytest.mark.parametrize("approve, yes", [
    (True, True), (False, False), (None, False), (1, True), (0, False), ("true", True), ("on", True), ("", False),
    (" FALSE ", False), ("0", False), ("no", False), ("N", False)])
def test_승인까지_할지를_똑같이_읽는다(twin, boss, house, approve, yes):
    """끈다는 뜻의 글자를 켠 것으로 읽으면 원하지 않은 환불이 나간다."""
    seen = _ask(twin, "naver_ingest_return", boss, house, {"reason": "INTENT_CHANGED", "approve": approve})
    assert _sent(seen)[0][1]["approve"] is yes and seen.result.json["data"]["approve"] is yes


@pytest.mark.parametrize("reason, kept", [
    ("", ""), ("   ", ""), (None, ""), ("  만드는 중 ", "만드는 중"), ("가" * 3000, "가" * RETURN_REJECT_REASON_MAX)])
def test_거부_문장을_똑같이_읽는다(twin, boss, house, reason, kept):
    seen = _ask(twin, "naver_ingest_return_reject", boss, house, {"reason": reason})
    assert seen.result.status_code == (200 if kept else 400)
    assert [args for args, _options in _sent(seen)] == ([(house, kept, boss)] if kept else [])


@pytest.mark.parametrize("name", JOBS)
def test_없는_번호로_부른_답이_같다(twin, boss, name):
    """취소와 반품은 집 전체면 그대로 대기열에 넣고, 거부와 승인은 거절한다."""
    seen = _ask(twin, name, boss, 99999)
    if name in WITH_ITEMS:
        data = seen.result.json["data"]
        assert len(seen.queue) == 1 and (data["rev"], data["err_at"], data["sync_at"]) == ("", "", "")
    else:
        assert seen.result.status_code == 400 and not seen.queue and not seen.db


@pytest.mark.parametrize("name", SWITCHES)
def test_붙은_주문이_없으면_누른_기록만_남는다(twin, boss, name):
    link = samples.link(None, "N-1", 1)
    link.external_order_no = None
    seen = _ask(twin, name, boss, link.id)
    assert seen.result.status_code == 200 and set(seen.db) == {"security_logs"}


@pytest.mark.parametrize("name", GOOD)
def test_몸이_비어_있으면_사유를_달라고_한다(twin, boss, house, name):
    seen = twin.same(f"naver_ingest:{name}", link_id=house, user_id=boss, request={"path": "/twin", "method": "POST"})
    assert seen.result.status_code == 400 and not seen.queue
