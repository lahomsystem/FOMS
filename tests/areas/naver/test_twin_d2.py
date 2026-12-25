"""줄 배지 · 처리 상태 · 진행 · 메뉴 배지 · 일부만 취소할 때의 거절이 옛 코드와 같은지 견준다."""

from __future__ import annotations

import itertools
import random
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest
from flask import g
from sqlalchemy.exc import SQLAlchemyError

import foms.areas.naver_desk.service.badge_count as new_badge
import foms.services.integrations.naver_commerce.triage_count as old_badge
import foms.web.admin.naver_ingest as old_page
from db import db_session
from foms.core.memo import once_per_request
from foms.services.integrations.naver_commerce.mapping import group_key_text
from models import User
from tests.areas.naver.samples import link, order, runner
from tests.areas.naver.shop import PHONES
from tests.support.naver_twin import DB, pair

REDIS_NAME = "foms:naver-triage-count:v1:NAVER:work"

# 줄마다 남은 처리 기록. 이름은 시험이 어느 갈래를 보는지 말해 준다.
SAVED: dict[str, dict[str, Any] | None] = {
    "기록 없음": None,
    "빈 칸": {"fulfillment": None, "return": None, "cancel": None, "claim_sync": None},
    "발주확인": {"fulfillment": {"place_confirmed_at": "2026-09-10T01:00:00"}},
    "발송": {"fulfillment": {"place_confirmed_at": "2026-09-10T01:00:00", "dispatched_at": "2026-09-11T01:00:00"}},
    "취소": {"fulfillment": {"canceled_at": "2026-09-12T01:00:00"}},
    "먼저 난 오류": {"fulfillment": {"last_error": "먼저", "last_error_at": "2026-09-12T02:00:00",
                                "last_error_action": "confirm"}},
    "나중 난 오류": {"fulfillment": {"last_error": "나중", "last_error_at": "2026-09-12T03:00:00",
                                "last_error_action": " Return-Reject "}},
    "같은 때 난 오류": {"fulfillment": {"last_error": "같은 때", "last_error_at": "2026-09-12T03:00:00",
                                 "last_error_action": "dispatch"}},
    "모르는 일의 오류": {"fulfillment": {"last_error": "모름", "last_error_at": "2026-09-13T03:00:00",
                                  "last_error_action": "없는일"}},
    "때 없는 오류": {"fulfillment": {"last_error": "때 없음", "last_error_action": "cancel"}},
    "글 없는 오류": {"fulfillment": {"last_error": " ", "last_error_at": "2026-09-14T03:00:00"}},
    "다시 읽음": {"claim_sync": {"refreshed_at": "2026-09-12T04:00:00"}},
    "더 최근에 다시 읽음": {"claim_sync": {"refreshed_at": "2026-09-12T05:00:00"}},
    "반품 접수": {"return": {"requested_at": "2026-09-12T06:00:00"}},
    "반품 승인": {"return": {"approved_at": "2026-09-12T07:00:00"}},
    "반품 거부": {"return": {"rejected_at": "2026-09-12T07:00:00"}},
    "취소 승인": {"cancel": {"approved_at": "2026-09-12T07:00:00"}},
}
HOUSES = [*([name] for name in SAVED), ["발주확인", "발송", "취소"], ["먼저 난 오류", "나중 난 오류", "같은 때 난 오류"],
          ["나중 난 오류", "먼저 난 오류"], ["모르는 일의 오류", "먼저 난 오류"], ["때 없는 오류", "먼저 난 오류"],
          ["글 없는 오류", "먼저 난 오류"], ["더 최근에 다시 읽음", "다시 읽음"], ["반품 접수", "반품 승인", "기록 없음"]]


def _houses(owner: Any = None) -> list[int]:
    """집마다 상품주문을 심고 집의 첫 줄 번호를 준다."""
    firsts = []
    for at, names in enumerate(HOUSES):
        rows = [link(owner, f"N-{at}", item) for item, _name in enumerate(names)]
        for row, name in zip(rows, names):
            row.triage_state = SAVED[name]
        firsts.append(rows[0].id)
    db_session.commit()
    return firsts


def _row(session: Any, link_id: int) -> Any:
    return session.get(old_page.ExternalOrderLink, link_id)


def test_집의_처리_상태가_같다(twin):
    ids = _houses()
    loose = link(None, "", 1)
    loose.external_order_no = None
    loose.triage_state = SAVED["발송"]
    db_session.commit()
    seen = twin.same(runner("naver_ingest:_fulfillment_state", [
        lambda run, session, one=one: run(session, _row(session, one)) for one in [*ids, loose.id]]), DB)
    states = dict(zip(map(tuple, HOUSES), seen.result))
    assert len({state["rev"] for state in seen.result[2:17]}) == 15  # 어느 기록이 바뀌어도 값이 달라진다
    assert states[("발주확인", "발송", "취소")] | {"rev": ""} == {
        "link_id": ids[17], "total": 3, "confirmed": 2, "dispatched": 1, "canceled": 1, "returned": 0,
        "last_error": "", "last_error_at": "", "last_error_action": "", "action_label": "", "sync_at": "", "rev": ""}
    worst = states[("먼저 난 오류", "나중 난 오류", "같은 때 난 오류")]
    assert (worst["last_error"], worst["action_label"]) == ("나중", "반품 거부")
    assert states[("모르는 일의 오류", "먼저 난 오류")]["last_error_action"] == ""
    assert states[("더 최근에 다시 읽음", "다시 읽음")]["sync_at"] == "2026-09-12T05:00:00"
    assert states[("반품 접수", "반품 승인", "기록 없음")]["returned"] == 1


def test_주문번호가_같아도_다른_집은_세지_않는_것이_같다(twin):
    here = link(None, "N-SPLIT", 1)
    there = link(None, "N-SPLIT", 2, phone=PHONES[1])
    there.raw_snapshot = {**there.raw_snapshot, "productOrder": {
        **there.raw_snapshot["productOrder"],
        "shippingAddress": {"name": "이영희", "tel1": PHONES[1], "baseAddress": "부산시 해운대구 보기로 1"}}}
    there.group_key = group_key_text(there.raw_snapshot)
    there.triage_state = SAVED["발송"]
    db_session.commit()
    seen = twin.same("naver_ingest:_fulfillment_state", DB, here)
    assert (seen.result["total"], seen.result["dispatched"]) == (1, 0)


def test_집을_못_찾으면_받은_줄만_세는_것이_같다(twin):
    one = link(None, "N-ALONE", 1)
    one.triage_state = SAVED["발송"]
    db_session.commit()
    twin.swap("naver_ingest:_household_of_link", lambda _db, _link: (None, []))
    seen = twin.same("naver_ingest:_fulfillment_state", DB, one)
    assert (seen.result["total"], seen.result["dispatched"]) == (1, 1)


def test_여러_집의_진행이_같다(twin):
    ids = _houses()
    other = link(None, "N-OTHER", 1)
    other.channel = "ELSE"
    checked = link(None, "N-CHECKED", 1)
    checked.place_order_status = "OK"
    db_session.commit()
    asked = [[], [987654], [other.id], [checked.id], ids, ids[::-1], *([one] for one in ids)]
    seen = twin.same(runner("naver_ingest:_fulfillment_progress", [
        lambda run, session, some=some: run(session, some) for some in asked]), DB)
    nothing, unknown, elsewhere, done, everything = seen.result[:5]
    assert nothing == unknown == {"links": 0, "place_pending": 0, "failed_links": 0, "last_error": "", "rev": ""}
    assert elsewhere["links"] == 0 and elsewhere["rev"]
    assert (done["links"], done["place_pending"]) == (1, 0)
    assert everything["links"] == sum(map(len, HOUSES))
    assert 0 < everything["place_pending"] < everything["links"]
    assert everything["last_error"] == "모름" and everything["failed_links"] == 15


def _groups() -> list[dict[str, Any]]:
    """배지와 갈래를 정하는 값을 고루 섞은 집."""
    choices = {
        "count": [None, 1, 3], "household_count": [None, 0, 2], "relation": [None, "NEW", " addon ", "REPAY"],
        "canceled": [False, False, True], "claim_blocking": [False, False, True], "claim_label": [None, "반품 요청"],
        "claim_money_back": [False, True], "place_pending": [False, True], "dispatched": [False, False, True],
        "order_id": [None, 7], "spec_filled": [False, True], "shipping_due": [None, "2026-09-20", "09-20", "2026-09", "26-09-20"],
        "household_dispatched": [None, False, True], "household_order_id": [None, 9],
        "household_spec_filled": [False, True],
    }
    pick = random.Random(7)
    made = []
    for _ in range(1500):
        group = {name: pick.choice(values) for name, values in choices.items()}
        made.append({name: value for name, value in group.items() if pick.random() < 0.8})
    return made


def test_줄의_갈래와_배지가_같다(twin):
    kinds = ("stop", "done", "spec", "send", "wait", "go")
    groups = _groups()
    views = twin.same(runner("naver_ingest:_row_view", [
        lambda run, _db, group=group: run(group) for group in groups]), DB).result
    assert {view["kind"] for view in views} == set(kinds)
    badges = twin.same(runner("naver_ingest:_row_badges", [
        lambda run, _db, group=group, kind=kind: run(group, kind)
        for group, kind in itertools.product(groups[:400], kinds)]), DB).result
    texts = {badge["text"] for row in badges for badge in row}
    assert {"2건 묶음", "3건 묶음", "추가결제", "재결제", "취소 완료", "주문 만들기", "규격 입력", "반품 요청",
            "발주확인 할 차례", "발주확인 완료", "발송기한 09-20", "발송기한 2026-09", "발송기한 -20", "주문 #7", "주문 #9"} == texts


class _Redis:
    """넣은 것을 적어 두는 가짜 Redis. ``broken`` 이면 읽기와 쓰기가 모두 실패한다."""

    def __init__(self, saved: Any = None, *, broken: bool = False) -> None:
        self.saved, self.broken, self.calls = saved, broken, []

    def get(self, name: str) -> Any:
        self.calls.append(("get", name))
        if self.broken:
            raise ConnectionError("끊김")
        return self.saved

    def setex(self, name: str, seconds: int, value: str) -> None:
        self.calls.append(("setex", name, seconds, value))
        if self.broken:
            raise ConnectionError("끊김")
        self.saved = value


def _no_redis() -> Any:
    raise RuntimeError("Redis 를 만들지 못함")


@pytest.fixture(params=[old_badge, new_badge], ids=["옛것", "새것"])
def badge(request, monkeypatch) -> SimpleNamespace:
    """옛 모듈과 새 모듈에 같은 가짜를 끼운다. 같은 시험을 둘 다 지나야 두 쪽이 같다."""
    module: ModuleType = request.param
    lists = old_page if module is old_badge else module
    stage = SimpleNamespace(module=module, now=1000.0, counted=0, error=None, groups=[{}, {"canceled": True}, {}])

    def work_groups(_db: Any, *, display: bool) -> tuple[list, bool]:
        assert display is False
        stage.counted += 1
        if stage.error:
            raise stage.error
        return stage.groups, False

    monkeypatch.setattr(lists, "_work_groups" if lists is old_page else "work_groups", work_groups)
    monkeypatch.setattr(module, "time", SimpleNamespace(monotonic=lambda: stage.now))
    stage.use = lambda client: monkeypatch.setattr(
        module, "get_dashboard_redis", client if callable(client) else lambda: client)
    stage.use(None)
    module.reset_triage_count_cache_for_tests()
    yield stage
    module.reset_triage_count_cache_for_tests()


@pytest.mark.parametrize("error", [SQLAlchemyError("DB"), TypeError("모양"), RuntimeError("그 밖"), KeyError("x")])
def test_배지를_세다_터져도_0_이다(badge, error):
    badge.error = error
    assert badge.module.compute_triage_pending_count(None) == 0
    assert badge.module.get_triage_pending_count(None) == 0
    assert badge.counted == 2


def test_배지는_30초_동안_다시_세지_않는다(badge):
    ask = badge.module.get_triage_pending_count
    assert ask(None) == 2
    badge.groups = []
    badge.now += 29.9
    assert (ask(None), badge.counted) == (2, 1)
    badge.now += 0.1
    assert (ask(None), badge.counted) == (0, 2)
    badge.module.remember_triage_pending_count("5")
    assert (ask(None), badge.counted) == (5, 2)


def test_배지는_Redis_에_같은_이름과_시간으로_넣는다(badge):
    client = _Redis()
    badge.use(client)
    ask = badge.module.get_triage_pending_count
    assert ask(None) == 2
    assert client.calls == [("get", REDIS_NAME), ("get", REDIS_NAME), ("setex", REDIS_NAME, 30, "2")]
    client.saved = b"11"
    assert (ask(None), badge.counted) == (11, 1)
    for strange in (None, b"abc"):  # 이 서버가 기억한 값이 있어도 Redis 를 믿고 다시 센다
        client.saved = strange
        assert ask(None) == 2
    assert badge.counted == 3


@pytest.mark.parametrize("client", [_no_redis, _Redis(broken=True)], ids=["못 만듦", "끊김"])
def test_Redis_가_고장_나면_이_서버에_기억한_값을_쓴다(badge, client):
    badge.use(client)
    ask = badge.module.get_triage_pending_count
    assert (ask(None), ask(None), badge.counted) == (2, 2, 1)


@pytest.mark.parametrize("known, count, counted", [(7, 7, 0), (0, 0, 0), ("7", 2, 1), (None, 2, 1)])
def test_이_요청에서_이미_센_수가_있으면_그것을_쓴다(app, badge, known, count, counted):
    with app.test_request_context("/"):
        g.wb_actionable_count = known
        if isinstance(known, int):  # 화면은 늘 숫자만 남긴다
            once_per_request("naver_desk.actionable_count", lambda: known)
        assert (badge.module._workbench_group_count(None), badge.counted) == (count, counted)
    assert badge.module._workbench_group_count(None) == 2  # 요청 밖


def test_배지가_진짜_목록에서_센_수가_같다(twin):
    _houses(order())
    link(None, "N-CANCEL", 1, "CANCEL_DONE")
    db_session.commit()
    seen = twin.same("triage_count:_workbench_group_count", DB)
    assert seen.result > 0


def _ask(run: Any, link_id: int | None, payload: dict) -> Any:
    """주소 함수처럼 답한다. 통과하면 고른 번호를 담는다."""
    row = _row(db_session, link_id) if link_id else None
    ids, refusal = run(db_session, row, link_id or 404404, payload)
    return refusal or {"ids": ids}


@pytest.mark.parametrize("cohort, who, payload, known, status", [
    ("me", "me", {}, True, 200),
    ("", None, {}, False, 200),
    ("me", "me", {"product_order_ids": "P-N-1-1"}, True, 400),
    ("me", "me", {"product_order_ids": [" ", None]}, True, 400),
    ("", "me", {"product_order_ids": []}, False, 400),
    ("", "me", {"product_order_ids": ["P-N-1-1"]}, True, 403),
    ("other", "me", {"product_order_ids": ["P-없음"]}, False, 403),
    ("me", None, {"product_order_ids": ["P-N-1-1"]}, True, 403),
    ("me", "me", {"product_order_ids": ["P-N-1-1"]}, False, 404),
    ("me", "me", {"product_order_ids": ["P-N-1-1", "P-없음", "P-남"]}, True, 400),
    ("me", "me", {"product_order_ids": [" P-N-1-2 ", "P-N-1-1", "P-N-1-2"]}, True, 200),
    ("all", None, {"product_order_ids": ["P-N-1-1"]}, True, 403),
    ("all", "me", {"product_order_ids": ["P-N-1-1"]}, True, 200),
])
def test_일부만_고른_취소를_거절하는_답이_같다(twin, monkeypatch, cohort, who, payload, known, status):
    user = User(username="scope", password="x", name="홍길동", role="STAFF", team="SALES", is_active=True)
    db_session.add(user)
    first = link(None, "N-1", 1)
    link(None, "N-1", 2)
    link(None, "N-2", 1)
    db_session.commit()
    user_id, link_id = user.id, first.id if known else None
    monkeypatch.setenv("FOMS_NAVER_PARTIAL_CLAIM_ENABLED", "1")
    monkeypatch.setenv("FOMS_NAVER_PARTIAL_CLAIM_COHORT",
                       {"me": str(user_id), "other": str(user_id + 1)}.get(cohort, cohort))
    old, new = pair("naver_ingest:_claim_scope_or_error")
    seen = twin.same((lambda: _ask(old, link_id, payload), lambda: _ask(new, link_id, payload)),
                     request={"path": "/", "method": "POST"}, user_id=user_id if who else None)
    assert seen.result.status_code == status
