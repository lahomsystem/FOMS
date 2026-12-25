"""날짜 판 — 최종 도면 기다림 · 생산 넘김 준비됨 카드는 도면팀 누구나 · 관리자에게 단추를 보인다(사장님 12-20).

사장님 12-20 "김한비가 고윤형 담당은 주문에 최종도면 올리기가 안되는데" · "관리자도 막혀있어":
판은 '내 일'(도면 담당이 나) 카드에만 [최종 도면 올리기]를 그리고 나머지는 [작업 열기]였다. 서버가 줄마다 ``act`` 를
실어 보내고(``can_upload_final_drawing`` — 상세 단추 · 전달 API 와 같은 술어), 화면은 ``mine || act`` 면 단계 단추를 그린다.
"""
from __future__ import annotations

import datetime
from pathlib import Path

import pytest

from db import db_session
from tests.support.drawing_workbench_paths import board_row
from models import Order
from tests.support.drawing_fix_transfer_seed import make_order, quiet, team  # noqa: F401  quiet · team = 시험 준비물

ROOT = Path(__file__).resolve().parents[2]
TODAY = datetime.date(2026, 12, 20)


def _board(oid: int, user, badge: str, role: str = "DRAWING") -> dict:
    order = db_session.get(Order, oid)
    row = {"id": oid, "customer_name": "정하늘", "bucket": "", "handover_badge": badge}
    return board_row(row, order, user=user, role=role, today=TODAY, detail_url=f"/d/{oid}")


@pytest.mark.parametrize("badge, st", [("waiting", "FINAL_WAIT"), ("ready", "READY")])
def test_other_drawer_and_admin_get_the_button(client, quiet, team, badge, st):
    oid = make_order(stage="CONFIRM", assignees=(team.drawer.id,))
    for who in (team.other, team.admin):                                # 담당 아닌 도면팀 · 관리자
        out = _board(oid, who, badge, role="ADMIN" if who is team.admin else "DRAWING")
        assert out["st"] == st and out["mine"] is False and out["act"] is True
    none_oid = make_order(stage="CONFIRM", assignees=())                # 담당이 없어도
    assert _board(none_oid, team.other, badge)["act"] is True


def test_negative_controls_sales_and_drawing_stage(client, quiet, team):
    oid = make_order(stage="CONFIRM", assignees=(team.drawer.id,))
    assert _board(oid, team.sales, "waiting", role="SALES")["act"] is False   # 영업은 아니다
    drawing_oid = make_order(stage="DRAWING", assignees=(team.drawer.id,))
    row = {"id": drawing_oid, "customer_name": "정하늘", "bucket": "IN_PROGRESS", "handover_badge": ""}
    out = board_row(row, db_session.get(Order, drawing_oid), user=team.other, role="DRAWING", today=TODAY, detail_url="")
    assert out["st"] == "IN_PROGRESS" and out["act"] is False            # 도면 단계는 지금처럼 담당 몫


def test_render_draws_stage_button_for_act_rows():
    render = (ROOT / "static/js/drawing/workbench-board-render.js").read_text(encoding="utf-8")
    assert "if (r.mine || r.act) {" in render


def test_detail_page_upload_button_open_for_other_drawer(client, quiet, team):
    """판에서 눌러 들어간 상세 — 담당 아닌 도면팀에게 [최종 도면 올리기]가 켜져 있다(서버 술어 can_send_drawing)."""
    from bs4 import BeautifulSoup

    from tests.support.drawing_fix_transfer_seed import login

    oid = make_order(stage="CONFIRM", assignees=(team.drawer.id,))
    login(client, team.other)
    resp = client.get(f"/erp/drawing-workbench/{oid}")
    assert resp.status_code == 200
    btn = BeautifulSoup(resp.get_data(as_text=True), "html.parser").select_one("[data-handover-upload]")
    assert btn is not None and not btn.has_attr("disabled")
    login(client, team.sales)                                           # 음성 대조군: 영업은 단추가 없거나 꺼져 있다
    soup = BeautifulSoup(client.get(f"/erp/drawing-workbench/{oid}").get_data(as_text=True), "html.parser")
    sales_btn = soup.select_one("[data-handover-upload]")
    assert sales_btn is None or sales_btn.has_attr("disabled")
