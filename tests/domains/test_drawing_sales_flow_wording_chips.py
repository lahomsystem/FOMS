"""도면 작업실 영업 흐름 정리(2026-12-16) — 차례 리본 · 마감 글 · 휴대폰 칩 셋 · 최근 시각 한국 시간 · 낱말.

* 차례 리본: 고객컨펌 뒤(CONFIRMED) 단계가 아직 고객컨펌이면 '완료'가 아니라 도면팀 차례. 생산으로 넘어간 뒤에만 '완료'.
* 칩 '최종 도면 기다림' 서버 거르기 · 숫자: 양성 + 음성 대조군.
* 휴대폰 칩 셋은 색이 있다(무채색 금지).
"""

from __future__ import annotations

import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from foms.services.orders.drawing_handover_view import _deadline_md, build_handover_view
from foms.web.drawing import workbench as wb

ROOT = Path(__file__).resolve().parents[2]


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


# --------------------------------------------------------------------------- 차례 리본


def test_turn_waiting_final_drawing_is_drawing_team_turn():
    drafter = wb._build_drawing_turn("CONFIRMED", True, True, False, 3, 1, handover="waiting")
    assert drafter["label"] == "도면팀 최종 도면 차례"
    assert drafter["tone"] == "mine"
    sales = wb._build_drawing_turn("CONFIRMED", True, False, True, 3, 1, handover="waiting")
    assert sales["label"] == "도면팀 최종 도면 차례"
    assert sales["tone"] == "other"


def test_turn_ready_means_drawing_team_hands_over():
    out = wb._build_drawing_turn("CONFIRMED", True, True, False, 3, 1, handover="ready")
    assert out["label"] == "도면팀 생산 넘김 차례" and out["tone"] == "mine"


def test_turn_done_only_after_production():
    """대조군: 넘김 배지가 없을 때(생산으로 넘어간 뒤 · 협력사)만 '완료'."""
    out = wb._build_drawing_turn("CONFIRMED", True, True, False, 3, 1, handover="")
    assert out["label"] == "완료" and out["tone"] == "done"
    # 확정이 아닌 상태는 배지가 있어도 영향이 없다.
    other = wb._build_drawing_turn("TRANSFERRED", True, False, True, 3, 1, handover="waiting")
    assert other["label"] == "영업 확인 차례"


# --------------------------------------------------------------------------- 최근 시각 한국 시간


def test_latest_event_at_is_kst_not_raw_utc():
    src = _read("foms/web/drawing/workbench.py")
    assert "format_datetime_kst(_history_event_at_raw(last_event or {}))" in src
    assert wb.format_datetime_kst("2026-12-15 07:16:05") == "2026-12-15 16:16:05"


# --------------------------------------------------------------------------- 도면 마감


def _wait_sd(*, construction: str | None) -> dict:
    sd = {
        "workflow": {"stage": "CONFIRM"},
        "drawing_status": "CONFIRMED",
        "drawing_current_files": [{"key": "a", "filename": "a"}],
        "drawing_transfer_history": [
            {"action": "TRANSFER", "transferred_at": "2026-12-13 01:00:00", "files": [{"key": "a"}]},
            {"action": "CONFIRM_RECEIPT", "at": "2026-12-14 04:07:00", "customer_ok": {"confirmed_by_customer": True}},
        ],
    }
    if construction:
        sd["schedule"] = {"construction": {"date": construction}}
    return sd


def _view(sd: dict) -> dict:
    order = SimpleNamespace(structured_data=sd, status="CONFIRM", is_erp_order=True, partner_org_id=None)
    return build_handover_view(order, sd, drawing_status="CONFIRMED")


def test_deadline_md_shown_only_while_waiting(monkeypatch):
    import datetime

    monkeypatch.setattr("foms.services.datetime_kst.get_today_kst", lambda: datetime.date(2026, 12, 15))
    waiting = _view(_wait_sd(construction="2026-12-18"))
    assert waiting["state"] == "wait"
    assert re.fullmatch(r"\d{1,2}/\d{1,2}", waiting["deadline_md"])
    # 2026-12-18(금) 앞 영업일 둘째 날 = 12/16(수)
    assert waiting["deadline_md"] == "12/16"


def test_deadline_md_empty_without_construction_date_or_when_ready():
    assert _view(_wait_sd(construction=None))["deadline_md"] == ""
    assert _deadline_md({}) == ""
    ready_sd = _wait_sd(construction="2026-12-18")
    ready_sd["drawing_transfer_history"].append(
        {"action": "TRANSFER", "final_upload": True, "transferred_at": "2026-12-15 02:00:00", "files": [{"key": "a"}]}
    )
    ready = _view(ready_sd)
    assert ready["ready"] is True and ready["deadline_md"] == ""


# --------------------------------------------------------------------------- 칩 '최종 도면 기다림' 거르기 · 숫자


def _rows() -> list[dict]:
    return [
        {"id": 1, "bucket": "TRANSFERRED", "in_queue": True, "handover_badge": ""},
        {"id": 2, "bucket": "CONFIRMED", "in_queue": True, "handover_badge": "waiting"},
        {"id": 3, "bucket": "CONFIRMED", "in_queue": True, "handover_badge": "ready"},
        {"id": 4, "bucket": "CONFIRMED", "in_queue": False, "handover_badge": "waiting"},
    ]


def _filter(rows, status):
    return wb._filter_workbench_rows(
        rows, focus_order_id=None, mine_only=False, unread_only=False, due_today_only=False,
        overdue_only=False, dday3_only=False, pending_only=False, assignee_filter="", q="",
        production_tab=False, status_filter=status,
    )


def test_handover_wait_filter_keeps_only_waiting_queue_rows():
    kept = _filter(_rows(), wb.HANDOVER_WAIT_STATUS)
    assert [r["id"] for r in kept] == [2]  # ready(3) · 큐 밖(4) · 확정 대기(1)는 빠진다


def test_transferred_filter_unchanged_negative_control():
    assert [r["id"] for r in _filter(_rows(), "TRANSFERRED")] == [1]


def test_handover_wait_stat_counts_only_waiting():
    stats = wb._workbench_stats(_rows(), {}, 5)
    assert stats[wb.HANDOVER_WAIT_STATUS] == 1
    assert stats["TRANSFERRED"] == 1
    assert stats["PRODUCTION"] == 5


# --------------------------------------------------------------------------- 휴대폰 칩 셋


def test_mobile_chips_exist_with_same_server_filters():
    html = _read("templates/drawing/partials/drawing_mobile_controls.html")
    for cls, status, label in (
        ("dw-chip--sales", "TRANSFERRED", "확정 대기"),
        ("dw-chip--wait", "HANDOVER_WAIT", "최종 도면 기다림"),
        ("dw-chip--prod", "PRODUCTION", "생산 중"),
    ):
        assert cls in html
        assert f"?status={status}" in html
        assert label in html
    assert "style=" not in html


def test_mobile_chip_colors_are_not_achromatic():
    css = _read("static/css/contexts/drawing/handover-badge.css")
    for cls in ("dw-chip--sales", "dw-chip--wait", "dw-chip--prod"):
        m = re.search(rf"\.foms-chip\.{cls}:not\(\.is-active\)\s*\{{([^}}]*)\}}", css)
        assert m, cls
        bg = re.search(r"background:\s*#([0-9a-fA-F]{6})", m.group(1))
        assert bg, cls
        r, g, b = (int(bg.group(1)[i:i + 2], 16) for i in (0, 2, 4))
        assert max(r, g, b) - min(r, g, b) >= 16, f"{cls} 배경이 무채색에 가깝다"


# --------------------------------------------------------------------------- 낱말 · 카드 · 긴급 · 생산 단추


def test_mobile_handoff_korean_title_and_urgent_while_waiting():
    html = _read("templates/drawing/partials/workbench_mobile_handoff.html")
    assert "Drawing Inbox" not in html and "DRAWING INBOX" not in html
    assert "<span>받은 도면</span>" in html
    assert "_waiting_final" in html and "_show_fixed_urgent" in html
    assert "도면 마감" in html


def test_queue_card_shows_sales_owner_line():
    html = _read("templates/drawing/partials/workbench_mobile_queue_card.html")
    assert "영업 담당 {{ r.manager_name or '-' }}" in html


def test_one_button_name_for_sales():
    from foms.services.orders.drawing_customer_send_bar import _LABELS

    assert _LABELS["ok"][0] == "고객컨펌 완료"
    assert _LABELS["ok_no_customer"][0] == "고객컨펌 완료"
    modals = _read("templates/drawing/partials/workbench_customer_send_modals.html")
    assert "고객 컨펌 완료" not in modals
