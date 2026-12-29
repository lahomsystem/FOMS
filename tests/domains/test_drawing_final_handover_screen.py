"""고객컨펌 뒤 '생산으로 넘기기' 화면 계약 — 2026-12-15 주문 6385 · 시안 Workbench · Handover · Sales.

* 읽기 모델(``drawing_handover_view``): 기다림(보라) · 준비됨(초록), 경로는 내지 않는다, 다 안 올렸으면 바 단추 꺼짐.
* 작업실 상세: 머리 배지 · 결정 바 자리 도면팀 칸 · 꺼진 [생산으로 넘기기] · 확인 창 글 · 영업 진행 칸 · 경로 칸 없음.
* 대조군: 다른 단계 · 다른 도면 상태 · 협력사 주문은 새 칸이 하나도 없고 결정 바 다음 할 일 칸이 그대로다.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from foms.services.auth.partner_scope import PARTNER_SOURCE_MARKER
from foms.services.orders import drawing_customer_send as cs_module
from foms.services.orders.drawing_handover_view import (
    apply_handover_to_bar,
    build_handover_view,
    empty_handover_view,
)
from foms.services.orders.final_drawing_gate import final_drawing_block
from tests.support.asset_urls import asset_url_call
from tests.support.drawing_detail_paths import HANDOVER_STYLE, detail_body_text
from tests.support.drawing_tab_send_pc_helpers import _bar, _inject, _order, _page, make_people

ROOT = Path(__file__).resolve().parents[2]
CSS = "css/contexts/drawing/workbench-final-handover.css"

HANDOVER_NOTE = "넘기면 생산 단계로 바뀌고 영업 담당에게 알림이 가요. 생산 화면에는 이 최종 도면 {n}장만 보여요."


# --------------------------------------------------------------------------- 읽기 모델


def _sd(*, total: int = 3, final: int = 0, stage: str = "CONFIRM", status: str = "CONFIRMED",
        partner: bool = False) -> dict:
    keys = [f"orders/fh/plan-{i}.png" for i in range(1, total + 1)]
    history = [
        {"action": "TRANSFER", "by_user_name": "도면", "transferred_at": "2026-12-13 01:00:00",
         "files": [{"key": k} for k in keys]},
        {"action": "CONFIRM_RECEIPT", "by_user_name": "김한비", "at": "2026-12-14 04:07:00",
         "customer_ok": {"confirmed_by_customer": True, "via": "kakao", "note": "카톡으로 확인 받음"}},
    ]
    if final:
        history.append({"action": "TRANSFER", "by_user_name": "박도면", "transferred_at": "2026-12-15 02:00:00",
                        "final_upload": True, "files": [{"key": k} for k in keys[:final]]})
    sd = {"workflow": {"stage": stage}, "drawing_status": status,
          "drawing_current_files": [{"key": k, "filename": k.rsplit("/", 1)[-1]} for k in keys],
          "drawing_transfer_history": history}
    if partner:
        sd["source"] = PARTNER_SOURCE_MARKER
    return sd


def _view(sd: dict, *, partner_org_id=None) -> dict:
    order = SimpleNamespace(structured_data=sd, status=sd["workflow"]["stage"], is_erp_order=True,
                            partner_org_id=partner_org_id)
    return build_handover_view(order, sd, drawing_status=sd["drawing_status"])


def test_wait_view_counts_and_server_reason():
    sd = _sd(total=3, final=1)
    view = _view(sd)
    assert view["show"] is True and view["state"] == "wait" and view["ready"] is False
    assert (view["total"], view["uploaded"], view["missing"]) == (3, 1, 2)
    order = SimpleNamespace(structured_data=sd, status="CONFIRM", is_erp_order=True, partner_org_id=None)
    assert view["message"] == final_drawing_block(order, sd=sd).reason
    assert view["confirmed_by"] == "김한비" and view["confirmed_at"] == "12/14 13:07"
    assert view["confirmed_day"] == "12/14" and view["note"] == "카톡으로 확인 받음"


def test_ready_view_has_uploader_and_more_count():
    view = _view(_sd(total=6, final=6))
    assert view["show"] is True and view["state"] == "ready" and view["ready"] is True
    assert view["message"] == "" and view["more"] == 2
    assert view["uploaded_by"] == "박도면" and view["uploaded_day"] == "12/15"


def test_view_never_carries_confirm_route():
    """확인 경로(카톡 등)는 화면값에 없다(2026-12-15 사장님)."""
    view = _view(_sd(final=3))
    assert "via" not in view and "kakao" not in str(view.values()) and "카톡" not in str(view.get("confirmed_by"))
    assert set(view) == set(empty_handover_view())


@pytest.mark.parametrize("kwargs,partner_org_id", [
    ({"stage": "PRODUCTION"}, None),
    ({"status": "TRANSFERRED"}, None),
    ({"partner": True}, None),
    ({}, 7),
])
def test_control_group_hides_everything(kwargs, partner_org_id):
    """대조군 — 고객컨펌 단계 · CONFIRMED · 우리 주문이 아니면 새 칸을 그리지 않는다."""
    view = _view(_sd(**kwargs), partner_org_id=partner_org_id)
    waiting = bool(kwargs.get("partner") or partner_org_id)
    assert view == {**empty_handover_view(), "waiting_partner": waiting}
    # 협력사를 기다리는 동안에는 [생산으로 넘기기]도 꺼 둔다.
    bar = [{"key": "approve_confirm", "tone": "success"}]
    assert apply_handover_to_bar(bar, view)[0]["tone"] == ("disabled" if waiting else "success")


def test_partner_order_opens_after_partner_asked_for_production():
    """협력사가 "이대로 만들어 주세요"를 누른 주문은 우리 주문과 같은 칸이 열리고, 누른 사람과 날이 보인다."""
    sd = _sd(partner=True)
    sd["blueprint"] = {"customer_confirmed": True, "confirmed_by": "가나 직원 (협력사)", "confirmed_at": "2026-12-29T03:00:00"}
    view = _view(sd, partner_org_id=7)
    assert view["show"] is True and view["confirmed_by"] == "가나 직원 (협력사)" and view["confirmed_day"] == "12/29"


def test_bar_approve_disabled_only_while_waiting():
    bar = _bar("rev_post", "approve_confirm", tone={"approve_confirm": "success"})
    waiting = apply_handover_to_bar(bar, _view(_sd(final=1)))
    assert [i["tone"] for i in waiting] == ["", "disabled"]
    assert apply_handover_to_bar(bar, _view(_sd(final=3))) == bar
    assert apply_handover_to_bar(bar, empty_handover_view()) == bar
    assert bar[1]["tone"] == "success"  # 원본은 그대로


def test_empty_customer_send_carries_empty_handover():
    assert cs_module.empty_customer_send_view()["handover"] == empty_handover_view()


# --------------------------------------------------------------------------- 작업실 화면


@pytest.fixture
def people():
    return make_people()


def _hv(**over) -> dict:
    hv = empty_handover_view()
    hv.update(show=True, state="wait", total=8, uploaded=3, missing=5, more=4,
              message="최종 도면을 아직 다 올리지 않았어요. 남은 5장을 올린 뒤에 넘겨 주세요.",
              confirmed_by="김한비", confirmed_at="12/14 13:07", confirmed_day="12/14",
              note="12/14 오후 카톡으로 도면 6장 확인 받음")
    hv.update(over)
    return hv


def _ready() -> dict:
    return _hv(state="ready", ready=True, uploaded=8, missing=0, message="", uploaded_by="박도면", uploaded_day="12/15")


def _drafter_page(client, monkeypatch, people, hv: dict):
    oid = _order(people["drafter"]["id"], status="CONFIRMED", stage="CONFIRM", files=6)
    bar = _bar("approve_confirm", tone={"approve_confirm": "" if hv.get("ready") else "disabled"})
    _inject(monkeypatch, {"bar": bar, "can_approve_after_confirm": True, "handover": hv})
    return oid, _page(client, people["drafter"], oid)


def test_ready_card_keeps_upload_button_to_fix_after_all_uploaded(client, monkeypatch, people):
    """12-21 핫픽스 — 다 올린 뒤에도 [최종 도면 올리기]가 남아 고칠 수 있다(전엔 사라져 잠긴 것처럼 보였다)."""
    oid, soup = _drafter_page(client, monkeypatch, people, _ready())
    card = soup.select_one('[data-handover-card][data-handover-state="ready"]')
    labels = [b.get_text(strip=True) for b in card.select(".dw-fh-actions > *")]
    assert labels[0] == "최종 도면 다시 보기" and labels[-1] == "생산으로 넘기기" and "최종 도면 올리기" in labels
    up = card.select_one("[data-handover-upload]")
    assert not up.has_attr("disabled") and up["data-bs-target"] == "#dwTransferModal"
    assert soup.select_one("#dwTransferModal") is not None


def test_wait_card_purple_with_disabled_handover_button(client, monkeypatch, people):
    oid, soup = _drafter_page(client, monkeypatch, people, _hv())
    card = soup.select_one('[data-handover-card][data-handover-state="wait"]')
    assert card is not None and "dw-fh-card" in card["class"] and "dw-fh-card--ready" not in card["class"]
    text = card.get_text(" ", strip=True)
    # 사장님 12-20 "리스트형으로" — 목록 줄처럼 칸 이름과 값을 한 줄에 둔다.
    assert [k.get_text(strip=True) for k in card.select(".dw-fh-col__k")] == ["주문", "시공일", "제품", "최종 도면", "도면 담당"]
    assert card.select_one("[data-handover-count]").get_text(strip=True) == "3/8장"
    assert "메모 · 12/14 오후 카톡으로 도면 6장 확인 받음" in text and "영업 · 김한비 · 12/14 13:07" in text
    assert "다 올리면 [생산으로 넘기기]가 켜져요" in text
    go = card.select_one("[data-customer-approve]")
    assert go.has_attr("disabled") and go.get_text(strip=True) == "생산으로 넘기기" and go["data-order-id"] == str(oid)
    assert card.select_one("[data-handover-upload]").get_text(strip=True) == "최종 도면 올리기"
    badge = soup.select_one("[data-handover-badge]")
    assert badge.get_text(strip=True) == "최종 도면 기다림" and "dw-fh-badge--wait" in badge["class"]
    # 결정 바에서 [생산으로 넘기기]를 한 번 더 그리지 않는다 · 확인 창은 다 올린 뒤에만 있다.
    assert len(soup.select('[data-bar-key="approve_confirm"]')) == 1
    assert soup.select_one("#dwHandoverModal") is None
    assert "경로" not in text


def test_ready_card_green_with_review_link_and_modal(client, monkeypatch, people):
    oid, soup = _drafter_page(client, monkeypatch, people, _ready())
    card = soup.select_one('[data-handover-card][data-handover-state="ready"]')
    assert card is not None and "dw-fh-card--ready" in card["class"]
    assert "최종 도면 8장을 다 올렸어요." in card.get_text(" ", strip=True)
    review = card.select_one("[data-handover-review]")
    assert review.name == "a" and review["href"] == "#dw-current-version"
    assert soup.select_one("#dw-current-version") is not None
    go = card.select_one("[data-customer-approve]")
    assert not go.has_attr("disabled") and go["data-order-id"] == str(oid)
    assert soup.select_one("[data-handover-badge]").get_text(strip=True) == "생산 넘김 준비됨"

    modal = soup.select_one("#dwHandoverModal")
    assert modal is not None and modal["data-order-id"] == str(oid)
    assert modal.select_one("#dwHandoverTitle").get_text(strip=True) == "③ 생산으로 넘길까요?"
    facts = modal.select_one("[data-handover-facts]").get_text(" ", strip=True)
    assert "고객 컨펌 · 12/14 김한비" in facts and "최종 도면 · 8장 모두 올림 · 12/15 박도면" in facts
    assert modal.select_one("[data-handover-note]").get_text(strip=True) == HANDOVER_NOTE.format(n=8)
    assert modal.select_one("[data-handover-submit]").get_text(strip=True) == "생산으로 넘기기"
    assert [b.get_text(strip=True) for b in modal.select("[data-bs-dismiss]")] == ["아직이요"]
    assert "d-none" in modal.select_one("[data-handover-error]")["class"]
    assert "카톡" not in facts and "경로" not in modal.get_text()


def test_sales_sees_progress_steps_not_buttons(client, monkeypatch, people):
    oid = _order(people["drafter"]["id"], status="CONFIRMED", stage="CONFIRM")
    _inject(monkeypatch, {"bar": _bar("rev_post", "production"), "can_approve_after_confirm": False, "handover": _hv()})
    soup = _page(client, people["sales"], oid)
    hint = soup.select_one("[data-approve-role-hint]")
    text = hint.get_text(" ", strip=True)
    assert "도면팀이 최종 도면을 올리고 생산으로 넘겨요" in text
    assert "영업은 더 누를 게 없어요. 생산으로 넘어가면 알림으로 알려 드려요." in text
    steps = [li.get_text(" ", strip=True) for li in hint.select("[data-handover-steps] li")]
    assert steps == ["✓ 고객컨펌 완료 · 12/14 13:07 김한비", "2 도면팀 최종 도면 올리기 · 기다리는 중",
                     "3 도면팀 생산으로 넘기기"]
    assert soup.select_one("[data-handover-card]") is None and soup.select_one("#dwHandoverModal") is None


def test_handover_empty_keeps_next_action_box(client, monkeypatch, people):
    """대조군 — handover 가 비면 결정 바 다음 할 일 칸 · 바 단추가 지금 그대로다."""
    oid = _order(people["drafter"]["id"], status="CONFIRMED", stage="CONFIRM")
    _inject(monkeypatch, {"bar": _bar("approve_confirm"), "can_approve_after_confirm": True})
    soup = _page(client, people["drafter"], oid)
    assert soup.select_one("[data-handover-card]") is None and soup.select_one("[data-handover-badge]") is None
    assert soup.select_one("#dwHandoverModal") is None
    assert "고객컨펌 완료 · 최종 도면을 올리고 생산으로 넘겨 주세요" in soup.get_text()
    go = soup.select_one('.dw-sidebar-actions [data-bar-key="approve_confirm"]')
    assert go is not None and not go.has_attr("disabled")


def test_bar_approve_disabled_tone_without_card(client, monkeypatch, people):
    """칸이 안 보이는 화면에서도 tone 이 disabled 면 바 단추가 꺼진다."""
    oid = _order(people["drafter"]["id"], status="CONFIRMED", stage="CONFIRM")
    _inject(monkeypatch, {"bar": _bar("approve_confirm", tone={"approve_confirm": "disabled"}),
                          "can_approve_after_confirm": True})
    go = _page(client, people["drafter"], oid).select_one('.dw-sidebar-actions [data-bar-key="approve_confirm"]')
    assert go.has_attr("disabled")


def test_css_linked_once():
    body = detail_body_text()
    assert body.count(HANDOVER_STYLE) == 1 and asset_url_call(HANDOVER_STYLE) in body
    css = (ROOT / "static" / CSS).read_text(encoding="utf-8")
    assert "font-size: calc(" in css
    assert "#8b5cf6" in css and "#10b981" in css
