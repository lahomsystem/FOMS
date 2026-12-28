"""보류 주문 줄 '보류' 표(사장님 답 2026-11-29 — "'보류' 표 붙이기": 주문 목록 줄과 도면 작업실 줄의 단계 옆).

보류에는 길이 둘이다 — ① 옛 상태 쓰기(``/api/update_order_status`` · 상태 칸만 ``ON_HOLD``, 단계는 그대로 — 오늘 고침
efe478c3f) ② 생산 화면 정식 [보류](``/api/orders/<id>/production/hold`` · hold 축 ``HELD``). 두 길 모두 실제 길로 걸고,
보류 아닌 도면 주문을 대조군으로 둔다. 표는 보류 둘에만 · 단계 배지 글은 '도면' 그대로 · 판정은 이미 읽은 칸만(쿼리 수 같음).
단계 칸 자체가 ``ON_HOLD`` 인 옛 꼴(운영엔 이제 없음)은 지금 동작 그대로(표 없음 · 단계 글 그대로).
이름 · 전화는 지어낸 값이다.
"""
from __future__ import annotations

import re

import pytest
from sqlalchemy import event

from db import db_session, engine
from foms.services.common import dashboard_cache as dc
from foms.services.erp_sync_columns import sync_erp_flat_columns
from models import Order
from tests.support.drawing_workbench_paths import patch_target
from tests.support.production_factory_seed import factory_user
from tests.support.production_part_claim_seed import login

TAG = '<span class="foms-hold-tag">보류</span>'


@pytest.fixture(autouse=True)
def _no_cache(monkeypatch):
    monkeypatch.delenv("REDIS_URL", raising=False)
    dc.reset_dashboard_cache_runtime_for_tests()
    yield
    dc.reset_dashboard_cache_runtime_for_tests()


def _order(name: str, *, stage: str = "DRAWING", status: str | None = None) -> int:
    sd = {
        "workflow": {"stage": stage, "stage_updated_at": "2026-11-20T00:00:00"},
        "parties": {"customer": {"name": name, "phone": "010-0000-0000"}},
        "items": [{"product_name": "붙박이장", "spec_width": "1500"}],
        "drawing": {"status": "PENDING"},
        "meta": {"draft": False, "finalized_at": "2026-11-01T00:00:00"},
    }
    order = Order(received_date="2026-11-01", customer_name=name, phone="010-0000-0000", address="가짜시 가짜구",
                  product="붙박이장", status=status or stage, is_erp_order=True, structured_data=sd)
    sync_erp_flat_columns(order, sd)
    db_session.add(order)
    db_session.commit()
    return order.id


@pytest.fixture
def world(client):
    admin = factory_user("한검수", role="ADMIN", team=None)
    login(client, admin)
    old_way = _order("정하늘")
    formal = _order("윤봄")
    plain = _order("서가을")
    r = client.post("/api/update_order_status", json={"order_id": old_way, "status": "ON_HOLD"})
    assert r.status_code == 200 and r.get_json()["success"], r.get_data(as_text=True)
    r = client.post(f"/api/orders/{formal}/production/hold", json={"active": True, "reason": "손님 사정"})
    assert r.status_code == 200 and r.get_json()["success"], r.get_data(as_text=True)
    db_session.expire_all()
    a, b = db_session.get(Order, old_way), db_session.get(Order, formal)
    # 두 길의 바탕 사실 — 옛 길은 상태 칸만, 정식 길은 hold 축. 단계는 둘 다 도면 그대로.
    assert (a.status, a.erp_stage_code, a.structured_data["workflow"]["stage"]) == ("ON_HOLD", "DRAWING", "DRAWING")
    assert b.structured_data["workflow"]["hold"]["active"] is True and b.erp_stage_code == "DRAWING"
    return {"client": client, "admin": admin, "held": (old_way, formal), "plain": plain}


def _cut(html: str, start: str, end: str) -> str:
    i = html.find(start)
    assert i >= 0, start
    j = html.find(end, i)
    assert j > i, end
    return html[i:j]


def _dash_row(html: str, oid: int) -> str:
    return _cut(html, f'<tr class="erp-main-row" data-order-id="{oid}"', "</tr>")


def _tablet_row(html: str, oid: int) -> str:
    return _cut(html, f'<tr class="erp-main-row foms-tqrow" data-order-id="{oid}"', "</tr>")


def _queue_card(html: str, oid: int) -> str:
    return _cut(html, f'<article class="queue-card foms-queue-card-v2" data-order-id="{oid}"', "</article>")


def _wb_row(html: str, oid: int) -> str:
    return _cut(html, f'data-href="/erp/drawing-workbench/{oid}?tab=timeline"', "</tr>")


def _wb_card(html: str, oid: int) -> str:
    m = re.search(rf'data-order-id="{oid}"\s+data-href="/erp/drawing-workbench/{oid}"', html)  # 템플릿 줄끝 CRLF
    assert m, oid
    return _cut(html, m.group(0), "</footer>")


def _shell_pages(world, monkeypatch) -> dict[str, str]:
    client = world["client"]
    out = {"pc": client.get("/erp/dashboard").get_data(as_text=True),
           "wb": client.get("/erp/drawing-workbench").get_data(as_text=True)}
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", str(world["admin"].id))
    out["shell"] = client.get("/erp/dashboard").get_data(as_text=True)
    out["queue"] = client.get("/erp/dashboard?view=queue").get_data(as_text=True)
    monkeypatch.delenv("ERP_MOBILE_V2_ENABLED")
    monkeypatch.delenv("FOMS_V3_SHELL_COHORT")
    return out


def test_hold_tag_on_both_hold_ways_only(world, monkeypatch):
    """대시보드 PC 줄 · 태블릿 줄 · 폰 목록 카드 · 도면 작업실 PC 줄 · 폰 카드 — 표는 보류 둘에만, 단계 글은 '도면' 그대로."""
    pages = _shell_pages(world, monkeypatch)
    cuts = {
        "dash_pc": (pages["pc"], _dash_row),
        "dash_tablet": (pages["shell"], _tablet_row),
        "dash_queue": (pages["queue"], _queue_card),
        "wb_pc": (pages["wb"], _wb_row),
        "wb_card": (pages["wb"], _wb_card),
    }
    for where, (html, cut) in cuts.items():
        for oid in world["held"]:
            assert cut(html, oid).count(TAG) == 1, (where, oid)
        assert TAG not in cut(html, world["plain"]), where
    # 단계 배지 글 그대로(표는 배지 바로 뒤 같은 칸)
    for oid in (*world["held"], world["plain"]):
        pc = _dash_row(pages["pc"], oid)
        assert re.search(r'<td data-col-key="stage" data-label="단계"><span class="badge bg-secondary"'
                         r'(?:\s+style="[^"]*")?>도면</span>(<span class="foms-hold-tag">보류</span>)?</td>', pc), oid
        assert 'foms-stage-badge--drawing">도면</span>' in _tablet_row(pages["shell"], oid)
        assert 'foms-stage-badge--drawing">도면</span>' in _queue_card(pages["queue"], oid)
    for oid in world["held"]:
        assert 'foms-stage-badge--drawing">도면</span><span class="foms-hold-tag">보류</span>' in _queue_card(pages["queue"], oid)
        assert re.search(r'<span class="badge [^"]+">[^<]+</span><span class="foms-hold-tag">보류</span>', _wb_row(pages["wb"], oid))
        assert re.search(r'chip--status">[^<]+</span><span class="foms-hold-tag">보류</span>', _wb_card(pages["wb"], oid))


def test_hold_judgment_two_ways_and_old_shape_unchanged(client):
    """판정 한 곳(erp_row_is_on_hold) — 상태 ON_HOLD 또는 hold 축 HELD. 단계 칸이 ON_HOLD 인 옛 꼴은 표 없음."""
    from foms.services.orders.state_axes import erp_row_is_on_hold

    class _O:  # 이미 읽은 칸만 보는지 — ORM 없이 값 둘로
        def __init__(self, status, sd):
            self.status, self.structured_data = status, sd

    assert erp_row_is_on_hold(_O("ON_HOLD", {"workflow": {"stage": "DRAWING"}}), "DRAWING")
    assert erp_row_is_on_hold(_O("DRAWING", {"workflow": {"stage": "DRAWING", "hold": {"active": True}}}), "DRAWING")
    assert erp_row_is_on_hold(_O("ON_HOLD", {"workflow": {"stage": "DRAWING", "hold": {"active": False}}}), "DRAWING")
    assert not erp_row_is_on_hold(_O("DRAWING", {"workflow": {"stage": "DRAWING", "hold": {"active": False}}}), "DRAWING")
    assert not erp_row_is_on_hold(_O("DRAWING", {"workflow": {"stage": "DRAWING"}}), "DRAWING")
    assert not erp_row_is_on_hold(_O("ON_HOLD", {"workflow": {"stage": "ON_HOLD"}}), "ON_HOLD")
    # 옛 꼴 실제 줄 — 단계 글 그대로 · 표 없음
    admin = factory_user("박반장", role="ADMIN", team=None)
    login(client, admin)
    old = _order("강단비", stage="ON_HOLD", status="ON_HOLD")
    row = _dash_row(client.get("/erp/dashboard").get_data(as_text=True), old)
    assert TAG not in row and ">ON_HOLD</span></td>" in row


def _count(fn):
    n = {"q": 0}

    def _before(*_a, **_k):
        n["q"] += 1

    event.listen(engine, "before_cursor_execute", _before)
    try:
        fn()
    finally:
        event.remove(engine, "before_cursor_execute", _before)
    return n["q"]


@pytest.mark.parametrize("url", ["/erp/dashboard", "/erp/drawing-workbench"])
def test_hold_tag_adds_no_query(world, monkeypatch, url):
    """판정을 끈 화면과 켠 화면의 쿼리 수가 같다(주문마다 쿼리 없음)."""
    client = world["client"]
    client.get(url)  # 예열(처음 한 번만 도는 쿼리 빼기)
    on = _count(lambda: client.get(url))
    from tests.support import board_paths as dto
    monkeypatch.setattr(*dto.patch_target("erp_row_is_on_hold"), lambda *_a: False)
    monkeypatch.setattr(*patch_target("row_is_on_hold"), lambda *_a: False)
    off_html = client.get(url).get_data(as_text=True)
    assert TAG not in off_html
    off = _count(lambda: client.get(url))
    assert on == off, (url, on, off)
