"""고객에게 보내기의 회차 · 문서 이름 · 번호 고르기 · 버튼 줄을 옛 규칙과 견준다."""

from __future__ import annotations

import datetime
from itertools import product
from types import SimpleNamespace
from typing import Any

import pytest

import foms.areas.drawing_confirm.service.customer_send as new
import foms.areas.drawing_confirm.service.customer_send_bar as new_bar
import foms.areas.drawing_confirm.service.handover_view as new_handover
import foms.areas.drawing_confirm.service.partial_view as new_partial
import foms.services.orders.drawing_confirm_partial_view as old_partial
import foms.services.orders.drawing_customer_send as old
import foms.services.orders.drawing_customer_send_bar as old_bar
import foms.services.orders.drawing_handover_view as old_handover
from tests.areas.drawing_confirm.customer_send_sides import PHONE, TODAY, fix, moved, same

SWITCH = "FOMS_SHARE_ROUND_DOC_LABEL"
HISTORIES: dict[str, Any] = {
    "없음": None, "목록 아님": {"action": "TRANSFER"}, "빈 목록": [], "요청만": [fix(1)],
    "1차": [moved(0)], "1차 추가": [moved(0), moved(5)], "2차": [moved(0), fix(3), moved(5)],
    "2차 추가": [moved(0), fix(3), moved(5), moved(9)], "답 기다림": [moved(0), fix(3)],
    "요청 둘": [moved(0), fix(3), fix(4), moved(5)], "3차": [moved(0), fix(3), moved(5), fix(7), moved(9)],
    "섞인 값": ["x", None, moved(0), 3, fix(2), moved(4)],
    "최종 도면": [moved(0), fix(1), moved(3), moved(9, final_upload=True)],
    "최종 도면만": [moved(9, final_upload=True)],
    "at 만": [{"action": "TRANSFER", "at": " 2026-09-20 03:00:00 "}], "시각 없음": [{"action": "TRANSFER"}],
}
DOCUMENTS = [None, [], "글", *({"drawing_transfer_history": h} for h in HISTORIES.values())]


def test_round_info() -> None:
    """이력마다 회차가 같다."""
    rounds = [same(old.drawing_round_info, new.drawing_round_info, sd) for sd in DOCUMENTS]
    assert {r[0] for r in rounds} == {0, 1, 2, 3}
    assert {r[3] for r in rounds} == {True, False}
    assert [same(old.round_text, new.round_text, n) for n in (-1, 0, 1, 2)] == ["", "", "1차", "2차"]


@pytest.mark.parametrize("value", [None, "", "0", "1", " 1 ", "2", "true", "on", "yes", "y", "TRUE", "11"])
def test_round_document_name(monkeypatch: pytest.MonkeyPatch, value: str | None) -> None:
    """스위치 값마다 고객에게 보이는 문서 이름과 공유 화면 제목이 같다. 켜지는 값은 1 하나다."""
    if value is None:
        monkeypatch.delenv(SWITCH, raising=False)
    else:
        monkeypatch.setenv(SWITCH, value)
    on = same(old.round_doc_label_enabled, new.round_doc_label_enabled)
    assert on is ((value or "").strip() == "1")
    names = {same(old.share_doc_label, new.share_doc_label, sd, kind)
             for sd in DOCUMENTS for kind in ("drawing", "estimate", "bundle", "", "other")}
    titles = {same(old.share_round_label, new.share_round_label, sd) for sd in DOCUMENTS}
    assert ("수정 도면(2차)·계약서" in names) is on
    assert titles == ({"", "2차", "3차"} if on else {""})


@pytest.mark.parametrize("body", [
    None, [], "drawing_tab", {}, {"source_screen": "drawing_tab"}, {"source_screen": "other"}, {"source_screen": ""},
    {"source_screen": ["drawing_tab"]}, {"source_screen": None}])
def test_send_tags(body: Any) -> None:
    """발송 기록에 적는 표지가 같다."""
    tags = [same(old.send_event_tags, new.send_event_tags, sd, body) for sd in DOCUMENTS]
    assert all(("source_screen" in t) is (body == {"source_screen": "drawing_tab"}) for t in tags)


@pytest.mark.parametrize("sd", [
    None, {}, {"parties": None}, {"parties": {"customer": {"phone": PHONE}}},
    {"parties": {"customer": {"phone": "02-123-4567"}}},
    {"parties": {"customer": {"phone": "02-123-4567 / 010-1111-2222"}}}])
@pytest.mark.parametrize("body", [
    None, [], {}, {"to_phone": None}, {"to_phone": ""}, {"to_phone": "  "}, {"to_phone": "010-0000-1111"},
    {"to_phone": "01000001111"}, {"to_phone": "010-12"}, {"to_phone": "02-123-4567"}, {"to_phone": "번호"},
    {"to_phone": 1000001111}, {"to_phone": 0}, {"to_phone": ["010-0000-1111"]}])
def test_send_phone(sd: Any, body: Any) -> None:
    """이번에 보낼 번호와 오류 코드가 같다. 틀린 번호를 적으면 주문에 적힌 번호로 대신 보내지 않는다."""
    phone, changed, error = same(old.resolve_send_phone, new.resolve_send_phone, sd, body)
    raw = body.get("to_phone") if isinstance(body, dict) else None
    if raw is not None and str(raw).strip():
        good = raw in ("010-0000-1111", "01000001111")
        assert (phone, changed, error) == (("01000001111", True, None) if good else (None, False, "INVALID_PHONE"))
    else:
        assert changed is False and error in (None, "no_valid_phone")


def test_empty_view_and_names() -> None:
    """빈 화면값의 키 차례와 다른 화면이 빌리는 이름이 같다."""
    assert len(same(old.empty_customer_send_view, new.empty_customer_send_view)) == len(new.CUSTOMER_SEND_KEYS)
    for name in ("BAR_KEYS", "BAR_ITEM_FIELDS", "CUSTOMER_SEND_KEYS", "SEND_SOURCE_SCREENS", "INVALID_PHONE",
                 "SHARE_ROUND_DOC_LABEL_ENV"):
        assert getattr(new, name) == getattr(old, name)
    first, second = new.empty_customer_send_view(), new.empty_customer_send_view()
    assert first["bar"] is not second["bar"] and first["handover"] is not second["handover"]


STATUSES = ("TRANSFERRED", "RETURNED", "CONFIRMED", "", "WAITING", "transferred", "confirmed", None)
STAGES = ("CONFIRM", "고객컨펌", "DRAWING", "PRODUCTION", "생산", "", None)
FLAGS = ("sales_side", "can_send", "sent_this_round", "can_confirm_receipt", "can_cancel_revision", "can_edit_revision",
         "can_approve_after_confirm", "show_urgent_call")


def test_bar_every_way() -> None:
    """상태 · 단계 · 권한 · 모바일 버튼 수의 모든 짝에서 버튼 줄이 같다."""
    seen: set[tuple[str, str, str]] = set()
    for status, stage, slots in product(STATUSES, STAGES, (0, 1, 2, 3, -1, None)):
        for flags in product((True, False), repeat=len(FLAGS)):
            asked = {"drawing_status": status, "stage_code": stage, "drawing_mobile_buttons": slots,
                     **dict(zip(FLAGS, flags, strict=True))}
            was, now = old_bar.build_customer_send_bar(**asked), new_bar.build_customer_send_bar(**asked)
            assert now == was, asked
            assert [list(i) for i in now] == [list(i) for i in was], asked
            seen |= {(i["key"], i["tone"], i["slot"]) for i in now}
    assert {key for key, _tone, _slot in seen} == set(new.BAR_KEYS)
    assert {slot for _key, _tone, slot in seen} == {"main", "more"}
    assert new_bar.MOBILE_BAR_MAIN_SLOTS == old_bar.MOBILE_BAR_MAIN_SLOTS


def test_sales_buttons() -> None:
    """영업 쪽 버튼과 함께 돌려주는 주 버튼 키도 같다."""
    names = ("can_send", "sent_this_round", "can_confirm_receipt", "can_cancel_revision", "can_edit_revision",
             "can_approve_after_confirm")
    primaries = set()
    for status, stage in product(STATUSES, STAGES):
        for flags in product((True, False), repeat=len(names)):
            asked = {"drawing_status": status, "stage_code": stage or "", **dict(zip(names, flags, strict=True))}
            now = new_bar._sales_items(**asked)
            assert now == old_bar._sales_items(**asked), asked
            primaries.add(now[1])
    assert primaries == {None, "ok", "send", "resend", "rev_customer", "rev_sales", "rev_post", "approve_confirm",
                         "edit_revision", "cancel_revision"}


ITEMS: list[Any] = [
    {"uid": "a", "product_name": " 붙박이장 ", "width": 1200, "spec_depth": "600", "quantity": 2},
    {"name": "책상", "height": "720", "quantity": " 3 "}, "글", {},
    {"uid": "b", "product_name": "선반", "cancel": {"reason": "customer_change"}},
    {"uid": "c", "name": "서랍", "cancel": {"reason": "other", "note": " 색 바꿈 "}},
    {"uid": "d", "cancel": {"reason": "x"}}, {"uid": "e", "cancel": {}}]
FILES: list[Any] = [
    {"key": "orders/1/a.png", "filename": "가.png", "item_uids": ["a", "b"]}, {"key": "orders/1/b.pdf"}, {}, None,
    {"key": "orders/1/c.png", "excluded_reason": "blank_sheet"},
    *({"key": f"orders/1/{r}.png", "excluded_reason": r} for r in ("item_cancelled", "not_selected", "x"))]


@pytest.mark.parametrize("sd", [
    None, "글", {}, {"items": {"uid": "a"}}, {"items": ITEMS[:1]}, {"items": ITEMS[:2]},
    {"items": ITEMS, "drawing_current_files": FILES, "drawing_excluded_files": FILES},
    {"items": ITEMS, "drawing_status": "CONFIRMED", "flags": {"estimate_needs_update": True}},
    {"items": ITEMS[:1], "drawing_status": "CONFIRMED"}, {"flags": "글"}, {"flags": {"estimate_needs_update": 1}},
    {"drawing_current_files": FILES[:1]}, {"drawing_excluded_files": FILES}])
def test_partial_views(sd: Any) -> None:
    """확정 창의 제품 칸과 확정 뒤 화면값이 같다."""
    same(old_partial.build_ok_scope, new_partial.build_ok_scope, sd)
    same(old_partial.build_confirm_result_view, new_partial.build_confirm_result_view, sd)


def test_cancel_labels() -> None:
    """취소한 제품에 붙는 글이 같다."""
    labels = [same(old_partial.cancel_label, new_partial.cancel_label, item) for item in [*ITEMS, None]]
    assert "취소 · 고객 변심" in labels and "취소 · 기타(색 바꿈)" in labels
    assert new_partial._EXCLUDE_LABELS == old_partial._EXCLUDE_LABELS
    assert new_partial.REASON_LABELS == old_partial._REASON_LABELS


UPLOAD = moved(60, final_upload=True, by_user_name="이영희")
OK = {"action": "CONFIRM_RECEIPT", "at": "2026-09-20 05:00:00", "by_user_name": "홍길동", "customer_ok": {"note": " 좋아요 "}}


@pytest.mark.parametrize("stage", ["CONFIRM", "PRODUCTION", "DRAWING"])
@pytest.mark.parametrize("status", ["CONFIRMED", "confirmed", "TRANSFERRED", None])
@pytest.mark.parametrize("partner", [None, 3])
def test_handover(monkeypatch: pytest.MonkeyPatch, stage: str, status: str | None, partner: int | None) -> None:
    """생산으로 넘기기 칸과, 최종 도면을 기다리는 동안 꺼지는 단추가 같다."""
    for module in (old_handover, new_handover):
        monkeypatch.setattr(module, "get_today_kst", lambda: TODAY)
    files = [{"key": f"orders/1/{n}.png", "filename": f"{n}.png"} for n in range(6)]
    documents: list[Any] = [
        None, {}, {"drawing_transfer_history": "글"},
        {"drawing_current_files": files, "drawing_transfer_history": [moved(0), OK]},
        {"drawing_current_files": files, "drawing_transfer_history": [{**OK, "customer_ok": "글", "at": None}],
         "schedule": {"construction": {"date": (TODAY + datetime.timedelta(days=14)).isoformat()}}},
        {"drawing_current_files": files[:2],
         "drawing_transfer_history": [OK, {**UPLOAD, "files": files[:2], "to_drawing_keys": [f["key"] for f in files]}]},
    ]
    bar = [{"key": "rev_post", "tone": "warning"}, {"key": "approve_confirm", "tone": "success"}]
    for sd in documents:
        doc = {**sd, "workflow": {"stage": stage}} if isinstance(sd, dict) else sd
        order = SimpleNamespace(id=1, status=stage, erp_stage_code=stage, structured_data=doc, partner_org_id=partner)
        shown = same(old_handover.build_handover_view, new_handover.build_handover_view, order, doc,
                     drawing_status=status)
        assert shown["show"] is (stage == "CONFIRM" and str(status).upper() == "CONFIRMED" and partner is None)
        same(old_handover.apply_handover_to_bar, new_handover.apply_handover_to_bar, bar, shown)
    for shown in ({"show": True, "ready": False}, {"show": True, "ready": True}, {"show": False}, {}):
        same(old_handover.apply_handover_to_bar, new_handover.apply_handover_to_bar, bar, shown)
    assert new_handover.HANDOVER_THUMB_LIMIT == old_handover.HANDOVER_THUMB_LIMIT
