"""고객에게 보내기 창의 화면값을 옛 규칙과 견준다."""

from __future__ import annotations

import copy
import json
from types import SimpleNamespace
from typing import Any

import pytest

import foms.areas.drawing_confirm.service.customer_send_view as new
import foms.areas.drawing_confirm.service.handover_view as new_handover
import foms.services.orders.drawing_customer_send_view as old
import foms.services.orders.drawing_handover_view as old_handover
from db import db_session
from models import Order
from tests.areas.drawing_confirm.customer_send_sides import (
    PHONE,
    TODAY,
    at,
    fix,
    link_row,
    moved,
    queries,
    same,
    sent_row,
)
from tests.areas.drawing_confirm.revision_sides import CUSTOMER, order_with

FIRST = [moved(0)]
MORE = [moved(0), moved(20)]
SECOND = [moved(0), fix(10), moved(20)]
SECOND_MORE = [*SECOND, moved(30)]
THIRD = [*SECOND, fix(24), fix(25), moved(30)]
SWITCHES = ("FOMS_SHARE_ROUND_DOC_LABEL", "FOMS_INLINE_EDIT_ENABLED",
            *(f"SOLAPI_TEMPLATE_SHARE_{kind}_ID_{brand}" for kind in ("BOTH", "CONSULT") for brand in ("HAUD", "LAHOM")))
ASKED = {"drawing_status": "TRANSFERRED", "sales_side": True, "can_confirm_receipt": True, "can_cancel_revision": True,
         "is_admin": False, "is_drawing_participant": False, "drawing_mobile_buttons": 0}


@pytest.fixture(autouse=True)
def _same_day(monkeypatch: pytest.MonkeyPatch) -> None:
    """오늘을 한 날로 붙들고 스위치를 모두 지운다."""
    for module in (old, new, old_handover, new_handover):
        monkeypatch.setattr(module, "get_today_kst", lambda: TODAY)
    for name in SWITCHES:
        monkeypatch.delenv(name, raising=False)


def _order(history: list[Any], drawing: str = "TRANSFERRED", *, stage: str = "DRAWING", phone: Any = PHONE,
           **more: Any) -> int:
    """이력을 통째로 정한 주문."""
    parties = {"customer": {"name": CUSTOMER, "phone": phone}, "manager": {"name": "홍길동"}, "orderer": {"name": "가짜사"}}
    order_id = order_with(drawing, stage=stage, extra={"parties": parties, **more})
    order = db_session.get(Order, order_id)
    order.structured_data = {**order.structured_data, "drawing_transfer_history": history}
    db_session.commit()
    return order_id


def _view(order_id: int, user: Any, *, sd: Any = "주문", reads: int | None = None, **more: Any) -> dict[str, Any]:
    """두 쪽의 화면값 · 키 차례 · 조회 문장이 같은지 보고 새 화면값을 돌려준다."""
    order = db_session.get(Order, order_id)
    document = order.structured_data if sd == "주문" else sd
    kept = copy.deepcopy(document)
    asked = {**ASKED, **more}
    got = []
    for module in (old, new):
        module.can_approve_after_confirm(user, order, document)  # 사람 · 주문을 미리 읽어 조회 수를 고르게 한다
        with queries() as seen:
            got.append((module.build_customer_send_view(db_session, order, document, user, **asked), seen))
    (was, was_read), (now, now_read) = got
    assert now == was
    assert json.dumps(now, ensure_ascii=False, default=repr) == json.dumps(was, ensure_ascii=False, default=repr)
    assert now_read == was_read
    if reads is not None:
        assert len(now_read) == reads
    assert document == kept
    return now


RECORDS: dict[str, list[tuple[float, dict[str, Any]]]] = {
    "안 보냄": [], "보냄": [(35, {})], "문자": [(35, {"way": "SHARE_SMS"})],
    "카톡 대신 문자": [(35, {"way": "SHARE_SMS", "source": "consult_fallback"})],
    "실패": [(35, {"status": "failed", "error": "invalid_phone"})],
    "모름": [(35, {"status": "failed", "error": "network"})], "보내는 중": [(35, {"status": "in_flight"})],
    "보낸 뒤 실패": [(35, {}), (36, {"status": "failed", "error": "auth"})],
    "앞 전달분": [(5, {}), (25, {})], "앞 전달분 뒤 실패": [(5, {}), (25, {}), (35, {"status": "failed"})],
    "앞 회차": [(5, {})], "앞 회차 표지": [(35, {"round_at": at(0), "round": 1})],
    "어제": [(-1500, {"round_at": at(30), "round": 2}), (-1500, {"round_at": at(0), "round": 1})],
}


@pytest.mark.parametrize("history", [FIRST, MORE, SECOND, SECOND_MORE, THIRD, [fix(1)], [], [{"action": "TRANSFER"}]],
                         ids=["1차", "1차 추가", "2차", "2차 추가", "3차", "요청만", "없음", "시각 없음"])
@pytest.mark.parametrize("name", RECORDS)
def test_sent_every_way(app: Any, staff: Any, history: list[Any], name: str) -> None:
    """회차와 보낸 결과와 열람의 짝마다 화면값이 같다."""
    order_id = _order(history)
    for minutes, payload in RECORDS[name]:
        sent_row(order_id, minutes, **payload)
    has_round = any(h.get("action") == "TRANSFER" for h in history)
    for links in ((), ({"views": 3, "seen": 40},), ({"seen": -5},), ({"seen": 2000},)):
        for link in links:
            link_row(order_id, 38, by=staff.sales.id, **link)
        for status in ("TRANSFERRED", "RETURNED", "CONFIRMED", "transferred", ""):
            for sales in (True, False):
                view = _view(order_id, staff.sales, drawing_status=status, sales_side=sales,
                             reads=2 if has_round else 0)
                assert bool(view["turn_hint"]) is (sales and has_round and status.upper() == "TRANSFERRED")
                assert bool(view["steps"]) is has_round


def test_words(app: Any, staff: Any) -> None:
    """화면에 나가는 글이 옛것과 같고, 정한 글 그대로다."""
    order_id = _order(SECOND)
    sent_row(order_id, 5)
    view = _view(order_id, staff.sales)
    assert (view["status_line"], view["turn_hint"]) == ("영업 → 고객 · 2차 아직 안 보냄", "2차 도착 · 고객에게 보여 줄 차례")
    assert view["prev_summary"] == "1차 · 보냄 · 수정요청 1건"
    share = link_row(order_id, 25, views=2, seen=30)
    sent_row(order_id, 25, share_id=share, round_at=at(20), round=2)
    view = _view(order_id, staff.sales)
    assert view["sent_text"] == "오늘 12:25 알림톡으로 보냈고 링크가 2번 열렸어요"
    assert view["status_line"] == "영업 → 고객 · 2차 보냄 12:25 알림톡 · 링크 열림 2번"
    assert view["turn_hint"] == "고객 답 기다리는 중 · 12:25 알림톡 · 링크 열림 2번"
    assert [s["state"] for s in view["steps"]] == ["done", "done", "now", "wait"]


@pytest.mark.parametrize(("link", "told"), [
    ({}, "보냈어요 · 아직 링크가 안 열렸어요"), ({"seen": 9}, "보냈어요 · 링크 열림 · 마지막 12:09"),
    ({"views": 1}, "보냈고 링크가 1번 열렸어요"), ({"views": 1, "seen": 9}, "보냈고 링크가 1번 열렸어요")])
def test_opened(app: Any, staff: Any, link: dict[str, Any], told: str) -> None:
    """열람 횟수와 마지막 시각 가운데 하나만 있어도 글이 같다."""
    order_id = _order(FIRST)
    sent_row(order_id, 5, share_id=link_row(order_id, 5, **link))
    assert _view(order_id, staff.sales)["sent_text"] == f"오늘 12:05 알림톡으로 {told}"


def test_link_only(app: Any, staff: Any) -> None:
    """링크만 만들었을 때의 글이 같다."""
    order_id = _order(FIRST)
    link_row(order_id, 5, by=staff.sales.id)
    view = _view(order_id, staff.sales)
    assert view["status_line"] == "영업 → 고객 · 1차 링크만 만듦 12:05"
    assert view["link_only_text"].startswith("12:05 링크를 만들었어요") and view["turn_hint"].startswith("1차 초안 도착")
    assert new.LINK_ONLY_NOTE == old.LINK_ONLY_NOTE


@pytest.mark.parametrize(("history", "told"), [
    (FIRST, "고객 화면에서도 도면이 사라져요"), (SECOND, "2차가 사라지고 1차가 다시 보여요"), (MORE, "앞 전달본이 다시 보여요")])
def test_cancel_warning(app: Any, staff: Any, history: list[Any], told: str) -> None:
    """보낸 도면의 전달을 취소하려 할 때만 알리고, 무엇이 사라지는지 세 갈래로 다르게 적는다."""
    order_id = _order(history)
    assert _view(order_id, staff.drawer, sales_side=False)["cancel_warning_text_pc"] == ""
    sent_row(order_id, 21, round_at=history[-1]["transferred_at"], round=1)
    for status in ("TRANSFERRED", "CONFIRMED", "RETURNED"):
        view = _view(order_id, staff.drawer, sales_side=False, drawing_status=status)
        assert (told in view["cancel_warning_text_pc"]) is (status == "TRANSFERRED")
        assert view["cancel_warning_text_pc"] == view["cancel_warning_text_mobile"]


def test_cancel_warning_after_failure(app: Any, staff: Any) -> None:
    """앞 전달분만 보냈으면 알리고, 이번 도면을 보내려다 실패했으면 알리지 않는다."""
    order_id = _order(MORE)
    sent_row(order_id, 5, round_at=at(0), round=1)
    view = _view(order_id, staff.drawer)
    assert "(12:05 알림톡)" in view["cancel_warning_text_pc"] and view["sent_earlier_text"] == "12:05 알림톡"
    assert view["status_line"].endswith("보냄 12:05 알림톡 · 추가 전달분은 아직 안 보냄")
    sent_row(order_id, 25, round_at=at(20), round=1, status="failed", error="balance")
    view = _view(order_id, staff.drawer)
    assert view["cancel_warning_text_pc"] == "" and view["failed_text"] == "12:25 알림톡 실패 · 잔액 부족"


@pytest.mark.parametrize(("phone", "masked"), [
    (PHONE, "010****5678"), ("01012345678", "010****5678"), ("011-123-4567", "011****4567"), ("02-123-4567", ""),
    ("010-12", ""), ("", ""), (None, ""), ("02-123-4567, 010-9999-8888", "010****8888")])
def test_phone(app: Any, staff: Any, phone: Any, masked: str) -> None:
    """번호는 가운데를 가려서만 보인다."""
    order_id = _order(FIRST, phone=phone)
    view = _view(order_id, staff.sales)
    assert (view["phone_masked"], view["has_phone"]) == (masked, bool(masked))
    if phone:
        assert phone not in json.dumps(view, ensure_ascii=False)


@pytest.mark.parametrize("value", [None, "", "0", "1", "true", " on "])
def test_switches(app: Any, staff: Any, monkeypatch: pytest.MonkeyPatch, value: str | None) -> None:
    """스위치와 템플릿 이름의 값마다 문서 이름 · 번호 고치기 · 템플릿 칸이 같다."""
    order_id = _order(SECOND)
    other = _order(SECOND, parties={"customer": {"name": CUSTOMER, "phone": PHONE}, "orderer": {"name": "라홈"}})
    for name in SWITCHES:
        if value is not None:
            monkeypatch.setenv(name, value)
        for oid in (order_id, other):
            for who in (*vars(staff).values(), None, SimpleNamespace(id=1, role="staff", team="SALES", name="홍길동")):
                for sales in (True, False):
                    view = _view(oid, who, sales_side=sales)
                    if not sales or who is None or who.role == "VIEWER":
                        assert view["can_save_phone"] is False
        monkeypatch.delenv(name, raising=False)
    for name in SWITCHES[2:]:
        monkeypatch.setenv(name, "T")
        seen = [_view(oid, staff.sales) for oid in (order_id, other)]
        on = [(v["bundle_both_template"], v["consult_template"]) for v in seen]
        mine = (("BOTH" in name), ("CONSULT" in name))
        assert on == ([(False, False), mine] if name.endswith("LAHOM") else [mine, (False, False)])
        monkeypatch.delenv(name)
    assert new.BOTH_TEMPLATE_ENV_PREFIX == old.BOTH_TEMPLATE_ENV_PREFIX


@pytest.mark.parametrize("stage", ["DRAWING", "CONFIRM", "PRODUCTION"])
@pytest.mark.parametrize("drawing", ["TRANSFERRED", "RETURNED", "CONFIRMED"])
def test_people(app: Any, staff: Any, stage: str, drawing: str) -> None:
    """사람과 단계마다 버튼 · 요청 고치기 · 고객컨펌 승인 칸이 같다."""
    history = [moved(0), fix(10, by_user_id=staff.sales.id, by_user_name="홍길동", files=[], source="customer")]
    order_id = _order(history if drawing == "RETURNED" else SECOND, drawing, stage=stage,
                      workflow={"stage": stage})
    bars, edits = set(), 0
    for who in (*vars(staff).values(), None):
        admin = getattr(who, "role", "") == "ADMIN"
        for sales, able, slots in ((True, True, 0), (True, False, 2), (False, True, 1), (False, False, 3)):
            view = _view(order_id, who, drawing_status=drawing, sales_side=sales, is_admin=admin,
                         can_confirm_receipt=able, can_cancel_revision=able, is_drawing_participant=not sales,
                         drawing_mobile_buttons=slots)
            assert view["can_customer_ok"] is able
            bars |= {b["key"] for b in view["bar"]}
            edits += bool(view["edit_revision"])
        order = db_session.get(Order, order_id)
        for sd in (order.structured_data, None, {}, "글", {"workflow": None}, {"workflow": {"stage": "고객컨펌"}}):
            same(old.can_approve_after_confirm, new.can_approve_after_confirm, who, order, sd)
    assert bool(edits) is (drawing == "RETURNED")
    assert "urgent_call" in bars
    assert ("approve_confirm" in bars) is (drawing == "CONFIRMED" and stage == "CONFIRM")


@pytest.mark.parametrize("sd", [None, "글", [], {}, {"drawing_current_files": [None, {}, {"key": "a"}]},
                                {"drawing_transfer_history": ["x", None, *SECOND], "drawing_current_files": None},
                                {"drawing_transfer_history": SECOND, "drawing_current_files": [{"key": "a"}]}])
def test_strange_documents(app: Any, staff: Any, sd: Any) -> None:
    """비었거나 이상한 문서에도 답이 같고, 도면이 없으면 보낼 수 없다."""
    order_id = _order(FIRST)
    view = _view(order_id, staff.sales, sd=sd)
    files = sd.get("drawing_current_files") if isinstance(sd, dict) else None
    assert view["can_send"] is bool([f for f in files or [] if f])
    _view(order_id, staff.sales, sd=sd, drawing_status=None)
