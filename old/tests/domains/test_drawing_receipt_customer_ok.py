"""수령 확정의 고객 OK 기록 + 확정 → 고객 컨펌 두 요청 흐름(설계서 2026-09-29 §4.2 · §3.6 · §7.1 S1).

* ``confirm-drawing-receipt`` 본문의 선택 키 ``customer_ok``·``customer_ok_via``·``customer_ok_note``
  가 마지막 ``CONFIRM_RECEIPT`` 이력 항목에 ``customer_ok`` 로 붙는다. 값이 이상하면 버리고
  확정은 진행한다(설명용 값으로 확정을 막지 않는다). 라우트 파일은 한 줄도 늘지 않는다.
* 도면 탭의 [고객 OK · 확정](영업)은 확정(고객컨펌 완료)까지만 한다. 생산으로 넘기기(``quest/approve``)는
  도면팀 + 관리자만 할 수 있다(2026-12-15) — 영업·CS 는 role 이 MANAGER 여도 403. 흐름이
  C21 게이트(도면 CONFIRMED 아니면 409)를 그대로 타고, 컨펌 가능 예측
  ``can_approve_after_confirm`` 이 승인 라우트와 **같은 quest 고르기**를 쓴다.
"""
from __future__ import annotations

from datetime import date


from db import db_session
from foms.services.orders.drawing_customer_send_view import can_approve_after_confirm
from models import Order
from tests.support.rendered_contexts import captured as _captured
from functools import partial
from tests.support.confirm_seed import mark_final_uploaded
from tests.support.users import create_user

SALES = "영업확정"


_user = partial(create_user, role="MANAGER", team="SALES", name=SALES)
_drafter = partial(create_user, role="STAFF", team="DRAWING", name="도면확정")


def _login(client, user):
    with client.session_transaction() as sess:
        sess["user_id"], sess["username"], sess["role"] = user.id, user.username, user.role


def _confirm_quest(*, status="OPEN", mode="assignee", required=("CS", "SALES"), created="2026-09-16T00:00:00",
                   completed=None):
    q = {
        "stage": "CONFIRM", "title": "고객 컨펌", "description": "", "owner_team": "SALES",
        "owner_person": "", "status": status, "required_approvals": list(required),
        "team_approvals": {}, "approval_mode": mode,
        "assignee_approval": {"approved": False, "approved_by": None, "approved_by_name": None,
                              "approved_at": None},
        "created_at": created, "updated_at": created,
    }
    if completed:
        q["completed_at"] = completed
    return q


def _order(*, stage="DRAWING", drawing_status="TRANSFERRED", quests=None, extra_history=()):
    order = Order(received_date=date.today().strftime("%Y-%m-%d"), customer_name="확정고객",
                  phone="010-7", address="서울", product="붙박이장", status=stage,
                  manager_name=SALES, is_erp_order=True, erp_stage_code=stage, structured_data={})
    db_session.add(order)
    db_session.commit()
    v1 = f"orders/{order.id}/drawing_wizard/exports/v1.png"
    order.structured_data = {
        "parties": {"customer": {"name": "확정고객", "phone": "010-2473-6730"}, "manager": {"name": SALES}},
        "workflow": {"stage": stage},
        "drawing_status": drawing_status,
        "drawing_current_files": [{"key": v1, "filename": "v1.png"}],
        "drawing_transfer_history": [
            {"action": "TRANSFER", "at": "2026-09-29 01:00:00", "files": [{"key": v1}],
             "previous_current_files": []},
            *extra_history,
        ],
        "quests": list(quests) if quests is not None else [_confirm_quest()],
    }
    db_session.commit()
    return order.id


def _sd(oid):
    db_session.expire_all()
    return dict(db_session.get(Order, oid).structured_data or {})


def _last_receipt(sd):
    return [h for h in sd["drawing_transfer_history"] if h.get("action") == "CONFIRM_RECEIPT"][-1]


def _confirm(client, oid, **body):
    return client.post(f"/api/orders/{oid}/confirm-drawing-receipt", json=body)


def _approve(client, oid, key="k-1"):
    return client.post(f"/api/orders/{oid}/quest/approve", json={"idempotency_key": key})


# ── ① ~ ③ 기록 ───────────────────────────────────────────────────────────────
def test_customer_ok_fields_attach_to_last_confirm_receipt(client):
    _login(client, _user("ok_a"))
    oid = _order()
    res = _confirm(client, oid, customer_ok=True, customer_ok_via="kakao", customer_ok_note="이대로 좋대요")
    assert res.status_code == 200, res.get_json()
    entry = _last_receipt(_sd(oid))
    assert entry["customer_ok"] == {"confirmed_by_customer": True, "via": "kakao", "note": "이대로 좋대요"}


def test_empty_body_keeps_today_entry(client):
    _login(client, _user("ok_b"))
    oid = _order()
    assert _confirm(client, oid).status_code == 200
    assert "customer_ok" not in _last_receipt(_sd(oid))


def test_bad_values_are_dropped_and_confirm_proceeds(client):
    _login(client, _user("ok_c"))
    oid = _order()
    res = _confirm(client, oid, customer_ok=False, customer_ok_via="fax", customer_ok_note="가" * 250)
    assert res.status_code == 200, res.get_json()
    sd = _sd(oid)
    assert sd["drawing_status"] == "CONFIRMED"
    ok = _last_receipt(sd)["customer_ok"]
    assert ok["confirmed_by_customer"] is False
    assert ok["via"] is None
    assert ok["note"] == "가" * 200


def test_non_string_note_is_dropped(client):
    _login(client, _user("ok_c2"))
    oid = _order()
    assert _confirm(client, oid, customer_ok=True, customer_ok_note={"x": 1}).status_code == 200
    ok = _last_receipt(_sd(oid))["customer_ok"]
    assert ok["note"] == "" and ok["via"] is None and ok["confirmed_by_customer"] is True


# ── ④ 영업이 확정 → 도면팀이 생산으로 넘기기 ─────────────────────────────────
def test_confirm_by_sales_then_drawing_team_approve_moves_to_production(client):
    sales = _user("ok_d")
    _login(client, sales)
    oid = _order()
    res = _confirm(client, oid, customer_ok=True)
    assert res.status_code == 200
    assert res.get_json()["new_stage"] == "CONFIRM"
    mark_final_uploaded(oid)
    _login(client, _drafter("ok_d_draw"))
    res2 = _approve(client, oid)
    assert res2.status_code == 200, res2.get_json()
    body = res2.get_json()
    assert body["success"] is True and body["auto_transitioned"] is True
    assert _sd(oid)["workflow"]["stage"] == "PRODUCTION"


def test_sales_manager_cannot_approve_confirm_stage_but_drawing_team_can(client):
    """음성 대조군(2026-12-15) — 영업은 role 이 MANAGER 여도 고객컨펌 승인이 403, 같은 주문을 도면팀은 통과한다."""
    sales = _user("ok_d2")
    _login(client, sales)
    oid = _order()
    assert _confirm(client, oid, customer_ok=True).status_code == 200
    denied = _approve(client, oid, key="k-sales")
    assert denied.status_code == 403, denied.get_json()
    sd = _sd(oid)
    assert sd["workflow"]["stage"] == "CONFIRM" and sd["drawing_status"] == "CONFIRMED"
    assert not (sd.get("blueprint") or {}).get("customer_confirmed")
    # CS 도 마찬가지.
    _login(client, create_user("ok_d2_cs", role="MANAGER", team="CS", name="씨에스"))
    assert _approve(client, oid, key="k-cs").status_code == 403
    assert _sd(oid)["workflow"]["stage"] == "CONFIRM"
    # 대조군: 도면팀은 같은 주문을 넘긴다.
    mark_final_uploaded(oid)
    _login(client, _drafter("ok_d2_draw"))
    ok = _approve(client, oid, key="k-draw")
    assert ok.status_code == 200, ok.get_json()
    assert _sd(oid)["workflow"]["stage"] == "PRODUCTION"


# ── ⑤ C21 고정 ───────────────────────────────────────────────────────────────
def test_c21_approve_on_returned_confirm_order_is_409(client):
    _login(client, _drafter("ok_e"))  # 도면 게이트(409)가 보이도록 승인 권한이 있는 도면팀으로
    oid = _order(stage="CONFIRM", drawing_status="RETURNED")
    res = _approve(client, oid)
    assert res.status_code == 409
    assert _sd(oid)["workflow"]["stage"] == "CONFIRM"


# ── ⑥ 컨펌 권한 없는 사용자 ─────────────────────────────────────────────────
def test_user_without_approve_right_confirms_but_approve_is_403(client):
    # 주문 담당 영업이라 확정은 되지만, 고객컨펌 승인(생산으로 넘기기)은 도면팀 몫이라 영업은 403 이다
    # (2026-12-15 — quest 가 생산팀 승인으로 넓혀 저장돼 있어도 같다).
    user = _user("ok_f", role="STAFF", team="SALES")
    _login(client, user)
    oid = _order(quests=[_confirm_quest(mode="team", required=("PRODUCTION",))])
    assert _confirm(client, oid, customer_ok=True).status_code == 200
    res = _approve(client, oid)
    assert res.status_code == 403
    sd = _sd(oid)
    assert sd["workflow"]["stage"] == "CONFIRM" and sd["drawing_status"] == "CONFIRMED"


# ── ⑦ 확정 뒤 재수정의 재확정 ────────────────────────────────────────────────
def test_reconfirm_after_production_cannot_predict_approve(app):
    user = _user("ok_g")
    oid = _order(stage="PRODUCTION", drawing_status="TRANSFERRED")
    order = db_session.get(Order, oid)
    assert can_approve_after_confirm(user, order, order.structured_data) is False


def test_predict_true_on_drawing_and_confirm_stage_for_drawing_team(app):
    user = _drafter("ok_g2")
    for stage in ("DRAWING", "CONFIRM", "고객컨펌"):
        oid = _order(stage=stage)
        order = db_session.get(Order, oid)
        assert can_approve_after_confirm(user, order, order.structured_data) is True, stage


def test_predict_false_for_sales_and_cs_even_as_manager(app):
    """음성 대조군 — 영업·CS 는 role 이 MANAGER 여도 같은 주문에서 False(2026-12-15)."""
    for team in ("SALES", "CS"):
        user = create_user(f"ok_g2_{team}", role="MANAGER", team=team, name=team)
        for stage in ("DRAWING", "CONFIRM"):
            oid = _order(stage=stage)
            order = db_session.get(Order, oid)
            assert can_approve_after_confirm(user, order, order.structured_data) is False, (team, stage)


def test_predict_false_for_production_team_user(app):
    user = _user("ok_g3", role="STAFF", team="PRODUCTION")
    oid = _order()
    order = db_session.get(Order, oid)
    assert can_approve_after_confirm(user, order, order.structured_data) is False


# ── ⑧ 확정만 → 바에 approve_confirm → 승인 → 생산 ──────────────────────────


def _bar_keys(app, client, oid):
    with _captured(app) as contexts:
        res = client.get(f"/erp/drawing-workbench/{oid}")
    assert res.status_code == 200
    cs = next(c for c in contexts if "customer_send" in c)["customer_send"]
    return [b["key"] for b in cs["bar"]], cs


def test_confirm_only_then_bar_approve_confirm_then_production(app, client):
    """영업 확정 → 영업 바엔 승인도 [생산 현황 보기]도 없음(아직 고객컨펌 단계) · 도면팀 바는 [생산으로 넘기기] 하나 → 승인 → 생산."""
    _login(client, _user("ok_h"))
    oid = _order()
    assert _confirm(client, oid, customer_ok=True).status_code == 200
    keys, cs = _bar_keys(app, client, oid)
    assert "approve_confirm" not in keys and "production" not in keys
    assert cs["can_approve_after_confirm"] is False
    mark_final_uploaded(oid)
    _login(client, _drafter("ok_h_draw"))
    keys_d, cs_d = _bar_keys(app, client, oid)
    assert keys_d[0] == "approve_confirm" and "production" not in keys_d
    assert cs_d["can_approve_after_confirm"] is True
    assert _approve(client, oid).status_code == 200
    assert _sd(oid)["workflow"]["stage"] == "PRODUCTION"
    keys_after, _ = _bar_keys(app, client, oid)
    assert "approve_confirm" not in keys_after
    _login(client, _user("ok_h_after"))
    keys_sales, _ = _bar_keys(app, client, oid)
    assert "approve_confirm" not in keys_sales and "production" in keys_sales


def test_confirm_only_without_right_shows_production_link(app, client):
    user = _user("ok_h2", role="STAFF", team="SALES")
    _login(client, user)
    oid = _order(quests=[_confirm_quest(mode="team", required=("PRODUCTION",))])
    assert _confirm(client, oid).status_code == 200
    keys, cs = _bar_keys(app, client, oid)
    assert "approve_confirm" not in keys
    assert cs["can_approve_after_confirm"] is False


# ── ⑨ 옛 팀 모드 quest ──────────────────────────────────────────────────────
def test_old_team_mode_quest_success_but_not_all_approved(client):
    _login(client, _user("ok_i"))
    oid = _order(quests=[_confirm_quest(mode="team", required=("CS", "SALES"))])
    assert _confirm(client, oid).status_code == 200
    mark_final_uploaded(oid)
    _login(client, _drafter("ok_i_draw"))
    res = _approve(client, oid)
    assert res.status_code == 200, res.get_json()
    body = res.get_json()
    assert body["success"] is True and body["all_approved"] is False
    assert body["missing_teams"]
    assert _sd(oid)["workflow"]["stage"] == "CONFIRM"


# ── ⑩ 같은 승인 두 번 ───────────────────────────────────────────────────────
def test_second_approve_is_already_transitioned(client):
    _login(client, _user("ok_j"))
    oid = _order()
    assert _confirm(client, oid).status_code == 200
    mark_final_uploaded(oid)
    _login(client, _drafter("ok_j_draw"))
    assert _approve(client, oid, key="k-a").status_code == 200
    res = _approve(client, oid, key="k-b")
    assert res.status_code == 409
    assert res.get_json()["code"] == "ALREADY_TRANSITIONED"


# ── ⑪ 예측과 승인 라우트가 같은 quest 를 고른다(모집단 안 대조군) ──────────
def test_prediction_picks_same_quest_as_approve_route(client):
    """같은 단계 quest 둘 — 완료된 것(SALES 승인)과 열린 것(PRODUCTION 팀 모드).

    고객컨펌 승인은 도면팀 몫이라(2026-12-15) 예측과 라우트가 같은 답이어야 한다. 도면팀은 어느 quest 를
    고르든 설 수 있으니, 고른 quest 가 같은지는 승인이 **열린 quest** 에 기록되는지로 본다.
    영업은 어느 quest 든 False / 403(음성 대조군).
    """
    sales = _user("ok_k")
    drafter = _drafter("ok_k_draw")
    done = _confirm_quest(status="COMPLETED", required=("SALES",), created="2026-09-10T00:00:00",
                          completed="2026-09-11T00:00:00")
    open_q = _confirm_quest(mode="team", required=("PRODUCTION",), created="2026-09-20T00:00:00")
    oid = _order(stage="CONFIRM", drawing_status="CONFIRMED", quests=[done, open_q])
    mark_final_uploaded(oid)
    order = db_session.get(Order, oid)
    assert can_approve_after_confirm(sales, order, order.structured_data) is False
    assert can_approve_after_confirm(drafter, order, order.structured_data) is True
    _login(client, sales)
    assert _approve(client, oid).status_code == 403
    _login(client, drafter)
    assert _approve(client, oid, key="k-1").status_code == 200
    quests = _sd(oid)["quests"]
    assert [q["status"] for q in quests if q["stage"] == "CONFIRM"][0] == "COMPLETED"
    assert quests[0].get("team_approvals") in ({}, None), "승인이 완료된 옛 quest 에 기록됐다 — 열린 quest 여야 한다"
    assert quests[1]["team_approvals"], "승인이 열린 quest 에 기록되지 않았다"
    # 대조군: 열린 quest 가 SALES 승인이어도 영업은 여전히 False / 403, 도면팀은 True / 200.
    open_sales = _confirm_quest(mode="assignee", required=("SALES",), created="2026-09-20T00:00:00")
    oid2 = _order(stage="CONFIRM", drawing_status="CONFIRMED", quests=[done, open_sales])
    mark_final_uploaded(oid2)
    order2 = db_session.get(Order, oid2)
    assert can_approve_after_confirm(sales, order2, order2.structured_data) is False
    assert can_approve_after_confirm(drafter, order2, order2.structured_data) is True
    _login(client, sales)
    assert _approve(client, oid2, key="k-2s").status_code == 403
    _login(client, drafter)
    assert _approve(client, oid2, key="k-2").status_code == 200
