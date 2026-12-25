"""영업 확정 전 재전달 = 최신 도면으로 교체 — 전달 화면 안내 계약(태블릿 '시트 전달'은 보낸 시트만 바꾼다, 사장님 2026-12-24).

2026-09-30 주문 5331: 확정 전 3회 전달이 도면 칸에 3장으로 남았다. 서버는 이제 mode 없는
재전달을 REPLACE_ALL 로 처리하므로(``perform_drawing_transfer``), 도면팀이 보내기 전에 "이전
도면은 빠지고 이번 도면이 최신 도면으로 교체"됨을 화면에서 알 수 있어야 한다.
"""
from __future__ import annotations

from pathlib import Path

from foms.services.orders.drawing_transfer_plan import pending_send_mode
from tests.support.drawing_workbench_paths import _sheet_transfer_replaced_count

ROOT = Path(__file__).resolve().parents[2]
WORKBENCH = ROOT / "templates/drawing/partials/workbench_detail_body.html"
SHEET = ROOT / "templates/drawing/partials/tablet_sheet_body.html"


def _sheets_sd(status: str, pending: dict) -> dict:
    return {
        "drawing_status": status,
        "drawing_current_files": [{"key": f"orders/x/{s}.png", "sheet_id": s} for s in ("a", "b", "c")],
        "drawing_wizard": {"sheets": [{"id": s} for s in ("a", "b", "c")], "pending": pending},
    }


def test_sheet_replaced_count_is_only_the_sent_sheets():
    for status in ("PENDING", "TRANSFERRED", "RETURNED", "CONFIRMED"):
        assert _sheet_transfer_replaced_count(_sheets_sd(status, {"b": {"key": "orders/x/b2.png"}})) == 1
        assert _sheet_transfer_replaced_count(_sheets_sd(status, {})) == 0
    assert _sheet_transfer_replaced_count({"drawing_status": "TRANSFERRED"}) == 0


def test_pending_send_mode_only_fills_the_blank_before_sales_confirm():
    assert pending_send_mode("", "TRANSFERRED") == "APPEND"
    assert pending_send_mode("REPLACE_ALL", "TRANSFERRED") == "REPLACE_ALL"
    for status in ("PENDING", "RETURNED", "CONFIRMED"):
        assert pending_send_mode("", status) == ""


def test_sheet_template_shows_latest_notice_when_replacing():
    body = SHEET.read_text(encoding="utf-8")
    assert "transfer_replaced_count" in body
    assert "data-foms-drawing-latest-notice" in body
    assert "다른 도면은 그대로 남습니다" in body


def test_workbench_transfer_modal_shows_latest_notice_before_confirm():
    body = WORKBENCH.read_text(encoding="utf-8")
    assert "{% if drawing_status == 'TRANSFERRED' and drawing_files %}" in body
    assert 'dw-transfer-latest-notice" role="note" data-foms-no-autodismiss>' in body  # 5초 뒤 저절로 닫히지 않는다
    assert "이미 보낸 도면이 {{ drawing_files|length }}장 있습니다." in body
    assert "최신 도면으로 교체됩니다. 진행할까요?" in body


def test_workbench_send_waits_for_a_picked_mode_and_never_says_done_on_failure():
    """이미 보낸 주문은 전달 모드를 골라야 보내고, 거절되면 단추 글이 처음 글('전달하기')로 돌아온다(사장님 2026-12-24)."""
    body = WORKBENCH.read_text(encoding="utf-8")
    send = body[body.index("async function submitTransfer()"):body.index("async function submitRevision()")]
    assert send.index("if (modeSelect && !modeSelect.value)") < send.index("const pickedMode") < send.index("confirm(")
    assert "전달 완료'" not in send.replace("'도면 전달 완료'", "")
    assert send.count("submitBtn.textContent = '전달하기';") == 2
    assert ">전달하기</button>" in body
    assert "이번에 보내지 않은 도면은 모두 빠집니다" in body and "다른 시트 도면은 그대로 남습니다" not in body


def _render_sheet(app, client, status: str, *, pending: bool) -> str:
    from werkzeug.security import generate_password_hash

    from db import db_session
    from models import Order, User

    user = User(username=f"dws_notice_{status.lower()}_{int(pending)}", password=generate_password_hash("pw"),
                name="도면 담당", role="ADMIN", team="DRAWING", is_active=True)
    db_session.add(user)
    db_session.commit()
    order = Order(
        received_date="2026-09-30", customer_name="안내 고객", phone="010-0000-0000",
        address="Seoul", product="붙박이장", status="DRAWING", manager_name="담당",
        is_erp_order=True, erp_stage_code="DRAWING",
        structured_data={
            "workflow": {"stage": "DRAWING"},
            **_sheets_sd(status, {"b": {"key": "orders/x/b2.png"}} if pending else {}),
            "assignments": {"drawing_assignee_user_ids": [user.id]},
        },
    )
    db_session.add(order)
    db_session.commit()
    with client.session_transaction() as sess:
        sess["user_id"] = user.id
        sess["username"] = user.username
        sess["role"] = user.role
    res = client.get(f"/erp/drawing-workbench/tablet-sheet/{order.id}")
    assert res.status_code == 200
    return res.get_data(as_text=True)


def test_sheet_route_notice_says_only_the_same_sheet_changes(app, client):
    html = _render_sheet(app, client, "TRANSFERRED", pending=True)
    assert "같은 시트의 이전 도면 1장이 새 도면으로 바뀝니다. 다른 도면은 그대로 남습니다." in html
    html = _render_sheet(app, client, "TRANSFERRED", pending=False)
    assert "data-foms-drawing-latest-notice" not in html
