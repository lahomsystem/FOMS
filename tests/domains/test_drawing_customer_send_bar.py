"""도면 탭 버튼 목록 ``customer_send.bar``(설계서 2026-09-29 §3.0 + 사용자 결정 Q5 ①③).

PC 결정 바와 모바일 하단 바가 같이 순회하는 서버 판정 목록. 상태별 키 순서, 도면팀 PC 긴급 호출
``urgent_call``, 요청 고치기 ``edit_revision``(반영 체크 전만), 모바일 넘침 ``slot`` 을 본다.
주문 시드·발송·화면값 읽기 도우미는 상태 읽기 모델 테스트와 같은 것을 쓴다.
"""
from __future__ import annotations

from foms.services.orders.drawing_customer_send import BAR_ITEM_FIELDS, BAR_KEYS
from foms.services.orders.drawing_customer_send_bar import build_customer_send_bar
from tests.domains.test_drawing_customer_send_status import (  # noqa: F401 — ata 는 fixture
    R1_AT,
    _cs,
    _login,
    _mutate_sd,
    _order,
    _send,
    _transfer,
    _user,
    ata,
)


# ── 버튼 목록(§3.0 + Q5) ─────────────────────────────────────────────────────
def _keys(cs):
    return [b["key"] for b in cs["bar"]]


def _assert_bar_shape(cs):
    for item in cs["bar"]:
        assert tuple(item) == BAR_ITEM_FIELDS, item
        assert item["key"] in BAR_KEYS
        assert item["slot"] in ("main", "more")
        assert item["label"]
        assert "내 의견" not in item["label"], item
        if item["key"] in ("rev_customer", "rev_sales", "rev_post"):
            assert item["label"] == "수정 요청", item


def test_revision_labels_are_unified_no_source_split():
    """수정 요청은 "고객 요청"·"내 의견"으로 나누지 않는다 — 세 키 모두 같은 라벨 "수정 요청"."""
    from foms.services.orders.drawing_customer_send_bar import _LABELS

    assert {_LABELS[k][0] for k in ("rev_customer", "rev_sales", "rev_post")} == {"수정 요청"}
    assert not any("내 의견" in label or "고객 요청" in label for label, _tone in _LABELS.values())


def test_bar_transferred_unsent(app, client):
    _login(client, _user("bar_a"))
    oid = _order()
    cs = _cs(app, client, oid)
    assert _keys(cs) == ["rev_sales", "send", "ok_no_customer"]
    assert all(b["slot"] == "main" for b in cs["bar"])
    _assert_bar_shape(cs)


def test_bar_transferred_sent(app, client, ata):
    _login(client, _user("bar_b"))
    oid = _order()
    _send(client, oid)
    cs = _cs(app, client, oid)
    assert _keys(cs) == ["resend", "rev_customer", "ok"]
    _assert_bar_shape(cs)


def test_bar_no_files_no_send(app, client):
    _login(client, _user("bar_c"))
    oid = _order(files=0, history=[_transfer(R1_AT, "x")])
    cs = _cs(app, client, oid)
    assert "send" not in _keys(cs) and cs["can_send"] is False


def test_bar_returned_edit_then_checked(app, client):
    _login(client, _user("bar_d"))
    oid = _order(drawing_status="RETURNED")
    _mutate_sd(oid, lambda sd: sd["drawing_transfer_history"].append(
        {"action": "REQUEST_REVISION", "at": "2026-09-21 01:00:00", "by_user_id": 1, "note": "폭 줄여 주세요",
         "source": "customer", "received_via": "kakao", "files": []}))
    cs = _cs(app, client, oid)
    assert _keys(cs) == ["edit_revision", "cancel_revision"]
    assert cs["edit_revision"]["note"] == "폭 줄여 주세요"
    assert cs["edit_revision"]["source"] == "customer"
    assert cs["edit_revision"]["received_via"] == "kakao"
    assert "send" not in _keys(cs)

    def _check(sd):
        sd["drawing_transfer_history"][-1]["review_check"] = {"checked": True}
    _mutate_sd(oid, _check)
    cs2 = _cs(app, client, oid)
    assert _keys(cs2) == ["cancel_revision"]
    assert cs2["edit_revision"] == {}


_CONFIRM_QUEST = {
    "stage": "CONFIRM", "status": "OPEN", "required_approvals": ["CS", "SALES"],
    "approval_mode": "assignee", "team_approvals": {}, "created_at": "2026-09-16T00:00:00",
}


def _confirm_stage_order():
    oid = _order(drawing_status="CONFIRMED", stage="CONFIRM")
    _mutate_sd(oid, lambda sd: sd.update(quests=[dict(_CONFIRM_QUEST)]))
    return oid


def test_bar_confirmed_confirm_stage_sales_has_no_approve_button(app, client):
    """영업은 고객컨펌 완료까지만 — 생산으로 넘기기는 도면팀 몫이다. 최종 도면을 기다리는 동안(생산 전)은
    [생산 현황 보기]도 두지 않는다(2026-12-16)."""
    _login(client, _user("bar_e"))
    cs = _cs(app, client, _confirm_stage_order())
    assert _keys(cs) == ["rev_post", "send"]
    assert "approve_confirm" not in _keys(cs) and "production" not in _keys(cs)


def test_bar_confirmed_confirm_stage_drawing_team_gets_approve_confirm(app, client):
    """도면팀 쪽 바: [생산으로 넘기기] 하나 + 긴급 호출."""
    _login(client, _user("bar_e2", role="STAFF", team="DRAWING", name="도면팀원"))
    cs = _cs(app, client, _confirm_stage_order())
    assert _keys(cs) == ["approve_confirm", "urgent_call"]
    approve = next(b for b in cs["bar"] if b["key"] == "approve_confirm")
    assert approve["label"] == "생산으로 넘기기" and approve["slot"] == "main"
    _assert_bar_shape(cs)


def test_bar_confirmed_confirm_stage_admin_keeps_approve_confirm(app, client):
    _login(client, _user("bar_e3", role="ADMIN", team=None, name="관리자"))
    cs = _cs(app, client, _confirm_stage_order())
    assert _keys(cs)[:3] == ["rev_post", "send", "approve_confirm"]


def test_bar_pure_function_approve_confirm_sides():
    """순수 함수 — 영업 쪽은 권한 있을 때만, 영업 쪽이 아닌 도면팀은 CONFIRMED · CONFIRM 일 때 단추 하나."""
    common = dict(
        sent_this_round=False, can_confirm_receipt=False, can_cancel_revision=False,
        can_edit_revision=False, show_urgent_call=False, drawing_mobile_buttons=0,
    )
    drawing = build_customer_send_bar(
        drawing_status="CONFIRMED", stage_code="CONFIRM", sales_side=False, can_send=False,
        can_approve_after_confirm=True, **common,
    )
    assert [(b["key"], b["label"], b["slot"]) for b in drawing] == [("approve_confirm", "생산으로 넘기기", "main")]
    # 대조군 1: 같은 도면팀이라도 승인 권한이 없거나 단계가 고객컨펌이 아니면 단추가 없다.
    assert build_customer_send_bar(
        drawing_status="CONFIRMED", stage_code="CONFIRM", sales_side=False, can_send=False,
        can_approve_after_confirm=False, **common,
    ) == []
    assert build_customer_send_bar(
        drawing_status="CONFIRMED", stage_code="PRODUCTION", sales_side=False, can_send=False,
        can_approve_after_confirm=True, **common,
    ) == []
    # 대조군 2: 영업 쪽은 권한이 없으면 생산 전에는 단추 없이 [수정 요청]·[보내기]만(최종 도면 기다리는 중),
    # 생산 단계에 들어간 뒤에만 production 링크가 붙고, 권한이 있으면(관리자) approve_confirm.
    sales = build_customer_send_bar(
        drawing_status="CONFIRMED", stage_code="CONFIRM", sales_side=True, can_send=True,
        can_approve_after_confirm=False, **common,
    )
    assert [b["key"] for b in sales] == ["rev_post", "send"]
    in_production = build_customer_send_bar(
        drawing_status="CONFIRMED", stage_code="PRODUCTION", sales_side=True, can_send=True,
        can_approve_after_confirm=False, **common,
    )
    assert [b["key"] for b in in_production] == ["rev_post", "send", "production"]
    admin = build_customer_send_bar(
        drawing_status="CONFIRMED", stage_code="CONFIRM", sales_side=True, can_send=True,
        can_approve_after_confirm=True, **common,
    )
    assert [b["key"] for b in admin] == ["rev_post", "send", "approve_confirm"]


def test_bar_transferred_drawing_team_gets_customer_ok(app, client, ata):
    """2026-12-21 사장님: 도면팀도 모든 주문의 고객컨펌 완료 — 보내기 · 수정 요청 없이 그 단추만."""
    _login(client, _user("bar_dw", role="STAFF", team="DRAWING", name="도면팀원"))
    oid = _order()
    cs = _cs(app, client, oid)
    assert _keys(cs)[0] == "ok_no_customer"
    assert not {"send", "resend", "rev_sales", "rev_customer"} & set(_keys(cs))
    _assert_bar_shape(cs)


def test_bar_pure_function_drawing_team_customer_ok():
    common = dict(
        drawing_status="TRANSFERRED", stage_code="DRAWING", sales_side=False, can_send=False,
        can_cancel_revision=False, can_edit_revision=False, can_approve_after_confirm=False,
        show_urgent_call=False, drawing_mobile_buttons=0,
    )
    sent = build_customer_send_bar(sent_this_round=True, can_confirm_receipt=True, **common)
    assert [b["key"] for b in sent] == ["ok"]
    unsent = build_customer_send_bar(sent_this_round=False, can_confirm_receipt=True, **common)
    assert [b["key"] for b in unsent] == ["ok_no_customer"]
    # 대조군: 권한이 없으면 단추가 없다.
    assert build_customer_send_bar(sent_this_round=False, can_confirm_receipt=False, **common) == []


def test_bar_confirmed_other_stage(app, client):
    _login(client, _user("bar_f"))
    oid = _order(drawing_status="CONFIRMED", stage="PRODUCTION")
    assert _keys(_cs(app, client, oid)) == ["rev_post", "send", "production"]


def test_bar_drawing_team_gets_customer_ok_and_urgent_call(app, client):
    _login(client, _user("bar_g", role="STAFF", team="DRAWING", name="도면팀원"))
    oid = _order()
    cs = _cs(app, client, oid)
    # 2026-12-21 사장님: 도면팀도 모든 주문의 고객컨펌 완료 — 영업의 보내기 · 수정 요청은 여전히 없다.
    assert _keys(cs) == ["ok_no_customer", "urgent_call"]
    assert cs["status_line"] == "영업 → 고객 · 1차 아직 안 보냄"
    assert cs["turn_hint"] == ""


def test_bar_admin_drawing_assignee_overflows_to_more(app, client):
    admin = _user("bar_h", role="ADMIN", team=None, name="관리자")
    _login(client, admin)
    oid = _order(assignees=[admin.id])
    cs = _cs(app, client, oid)
    keys = _keys(cs)
    assert keys[:3] == ["rev_sales", "send", "ok_no_customer"] and keys[-1] == "urgent_call"
    slots = {b["key"]: b["slot"] for b in cs["bar"]}
    # 도면 쪽 버튼 둘(전달·전달 취소)이 바에 있어 영업 쪽은 주 버튼 하나만 바에 남는다.
    assert slots["send"] == "main"
    assert slots["rev_sales"] == "more" and slots["ok_no_customer"] == "more"


def test_bar_pure_function_primary_first_in_slots():
    bar = build_customer_send_bar(
        drawing_status="TRANSFERRED", sales_side=True, can_send=True, sent_this_round=True,
        can_confirm_receipt=True, can_cancel_revision=True, can_edit_revision=False,
        can_approve_after_confirm=False, stage_code="DRAWING", show_urgent_call=False,
        drawing_mobile_buttons=1,
    )
    assert [b["key"] for b in bar] == ["resend", "rev_customer", "ok"]
    slots = {b["key"]: b["slot"] for b in bar}
    assert slots["ok"] == "main" and slots["resend"] == "main" and slots["rev_customer"] == "more"


def test_bar_edit_revision_for_requester_outside_sales_side():
    """담당이 바뀌어 영업 쪽이 아닌 요청자도 서버는 고치기를 허용한다 — 버튼도 같은 조건으로 준다."""
    bar = build_customer_send_bar(
        drawing_status="RETURNED", sales_side=False, can_send=False, sent_this_round=False,
        can_confirm_receipt=False, can_cancel_revision=False, can_edit_revision=True,
        can_approve_after_confirm=False, stage_code="DRAWING", show_urgent_call=False,
        drawing_mobile_buttons=0,
    )
    assert [(b["key"], b["slot"]) for b in bar] == [("edit_revision", "main")]
    # 대조군: 같은 사람이라도 반영 체크 뒤(고치기 불가)면 아무 버튼도 없다.
    none = build_customer_send_bar(
        drawing_status="RETURNED", sales_side=False, can_send=False, sent_this_round=False,
        can_confirm_receipt=False, can_cancel_revision=False, can_edit_revision=False,
        can_approve_after_confirm=False, stage_code="DRAWING", show_urgent_call=False,
        drawing_mobile_buttons=0,
    )
    assert none == []


def test_bar_requester_after_manager_change_sees_edit_button(app, client):
    requester = _user("bar_i", name="옛담당")
    _login(client, requester)
    oid = _order(drawing_status="RETURNED")

    def _req(sd):
        sd["drawing_transfer_history"].append(
            {"action": "REQUEST_REVISION", "at": "2026-09-21 01:00:00", "by_user_id": requester.id,
             "note": "폭 줄여 주세요", "files": []})
        sd["parties"]["manager"] = {"name": "새담당"}
    _mutate_sd(oid, _req)
    cs = _cs(app, client, oid)
    assert cs["edit_revision"]["note"] == "폭 줄여 주세요"
    assert "edit_revision" in _keys(cs)
