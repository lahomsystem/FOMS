"""고객컨펌 뒤 최종 도면 올리기 → 생산으로 넘기기(2026-12-15 주문 6385).

A. 고객컨펌 · CONFIRMED 주문에 도면팀이 도면을 보내면 '최종 도면 올림' — 상태 CONFIRMED 그대로, 이력에 ``final_upload``,
   재확정 · 전달 알림 없음, ``replace_of`` 로 바꿔 끼움(겹치지 않음). 일반 단계 전달은 지금처럼 TRANSFERRED.
B. 넘기기 게이트(FINAL_DRAWING_PENDING) 음성 대조군 — 0장 · 일부 · 전부 · 일반 전달로 풀린 건 · 바로 반영 줄 · 영업 실행자.
C. 넘기기 성공 알림은 영업 담당에게만(생산팀 0건, 넘긴 사람이 영업 담당 본인이면 0건).
"""
from __future__ import annotations

import copy

import pytest

from db import db_session
from foms.services.orders.final_drawing_gate import final_drawing_progress, final_upload_keys
from foms.services.orders.order_transition_service import DrawingGateBlockedError
from foms.services.orders.quest_transition_service import advance_stage_on_quest_completion
from models import Notification
from tests.support.confirm_seed import (
    DEFAULT_DRAWING_KEY,
    confirmed_drawing_sd,
    login_as,
    reload_order,
    seed_erp_order,
    seed_user,
)
from tests.support.drawing_fix_transfer_seed import (  # noqa: F401 — quiet · team 은 픽스처
    last_transfer,
    login,
    make_order,
    manual_key,
    names,
    quiet,
    sd_of,
    send,
    team,
)
from tests.support.quest_seed import confirm_quest_completed, confirm_quest_open

_SECOND_KEY = "orders/0/drawing_wizard/exports/v2.png"


def _notes(oid: int, kind: str) -> list[Notification]:
    db_session.expire_all()
    return db_session.query(Notification).filter_by(order_id=oid, notification_type=kind).all()


# --------------------------------------------------------------------------- #
# A. 최종 도면 올림
# --------------------------------------------------------------------------- #
def test_final_upload_keeps_confirmed_and_marks_history(client, quiet, team):
    oid = make_order(2, stage="CONFIRM", assignees=(team.drawer.id,))
    login(client, team.drawer)

    resp = send(client, "drawing", oid, "s0", "s1")

    body = resp.get_json()
    assert resp.status_code == 200, body
    assert body["final_upload"] is True and body["final_progress"]["ready"] is True
    sd = sd_of(oid)
    assert sd["drawing_status"] == "CONFIRMED"
    assert last_transfer(sd).get("final_upload") is True
    assert names(sd) == ["s0-v2.png", "s1-v2.png"]
    assert final_drawing_progress(sd) == {"total": 2, "uploaded": 2, "missing": 0, "ready": True}
    for kind in ("DRAWING_TRANSFERRED", "DRAWING_CUSTOMER_CONFIRMED"):
        assert _notes(oid, kind) == [], kind


def test_final_upload_manual_replace_of_swaps_without_duplicate(client, quiet, team):
    oid = make_order(2, stage="CONFIRM", assignees=(team.drawer.id,), manual=(1,))
    login(client, team.drawer)
    new_manual = {"key": manual_key(oid, "up1-v2"), "filename": "up1-v2.pdf", "replace_of": manual_key(oid, "up1")}

    resp = send(client, "drawing", oid, "s0", manual=[new_manual])

    assert resp.status_code == 200, resp.get_json()
    sd = sd_of(oid)
    keys = [f["key"] for f in sd["drawing_current_files"]]
    assert len(keys) == 2
    assert manual_key(oid, "up1-v2") in keys and manual_key(oid, "up1") not in keys
    assert sd["drawing_status"] == "CONFIRMED"


def test_normal_stage_transfer_still_transferred(client, quiet, team):
    """대조군 — 도면 단계 전달은 지금처럼 TRANSFERRED(최종 도면 올림 표시 없음)."""
    oid = make_order(2, stage="DRAWING", assignees=(team.drawer.id,))
    login(client, team.drawer)

    resp = send(client, "drawing", oid, "s0", "s1")

    assert resp.status_code == 200, resp.get_json()
    sd = sd_of(oid)
    assert sd["drawing_status"] == "TRANSFERRED"
    assert not last_transfer(sd).get("final_upload")


def test_cancel_final_upload_keeps_confirmed_and_drops_keys(client, quiet, team):
    oid = make_order(2, stage="CONFIRM", assignees=(team.drawer.id,))
    login(client, team.drawer)
    assert send(client, "drawing", oid, "s0", "s1").status_code == 200
    assert final_upload_keys(sd_of(oid))

    resp = client.post(f"/api/orders/{oid}/cancel-transfer", json={})

    assert resp.status_code == 200, resp.get_json()
    sd = sd_of(oid)
    assert sd["drawing_status"] == "CONFIRMED"
    assert final_upload_keys(sd) == set()
    assert final_drawing_progress(sd)["ready"] is False


# --------------------------------------------------------------------------- #
# B. 넘기기 게이트 — 음성 대조군
# --------------------------------------------------------------------------- #
def _pair(tag: str):
    return seed_user(f"fh_s_{tag}", team="SALES"), seed_user(f"fh_d_{tag}", team="DRAWING")


def _sd_without_final(**overrides) -> dict:
    sd = confirmed_drawing_sd(**overrides)
    sd["drawing_transfer_history"] = [h for h in sd["drawing_transfer_history"] if not h.get("final_upload")]
    return sd


def _approve(client, oid: int):
    return client.post(f"/api/orders/{oid}/quest/approve", json={})


def _assert_final_blocked(resp, oid: int) -> dict:
    body = resp.get_json()
    assert resp.status_code == 409, body
    assert body["code"] == "FINAL_DRAWING_PENDING"
    assert reload_order(oid).erp_stage_code == "CONFIRM"
    return body


def test_gate_blocks_when_no_final_upload(client):
    sales, drafter = _pair("zero")
    oid = seed_erp_order("CONFIRM", sales=sales, drafter=drafter, quests=[confirm_quest_open()], **_sd_without_final())
    login_as(client, drafter)

    body = _assert_final_blocked(_approve(client, oid), oid)
    assert "최종 도면" in body["message"]


def test_gate_blocks_when_some_sheets_missing(client):
    sales, drafter = _pair("some")
    sd = confirmed_drawing_sd()
    sd["drawing_current_files"].append({"key": _SECOND_KEY, "filename": "v2.png"})
    oid = seed_erp_order("CONFIRM", sales=sales, drafter=drafter, quests=[confirm_quest_open()], **sd)
    login_as(client, drafter)

    body = _assert_final_blocked(_approve(client, oid), oid)
    assert "남은 1장" in body["message"]


def test_gate_passes_when_all_uploaded(client, monkeypatch):
    monkeypatch.setattr("foms.api.quest._finalize_handed_alert", lambda *a, **k: None)
    sales, drafter = _pair("all")
    oid = seed_erp_order("CONFIRM", sales=sales, drafter=drafter, quests=[confirm_quest_open()],
                         **confirmed_drawing_sd())
    login_as(client, drafter)

    resp = _approve(client, oid)

    assert resp.status_code == 200, resp.get_json()
    assert reload_order(oid).erp_stage_code == "PRODUCTION"


def test_reopened_by_normal_transfer_is_drawing_status_block(client):
    """일반 전달로 확정이 풀린 건은 먼저 DRAWING_STATUS 로 막힌다(최종 도면 게이트보다 앞)."""
    sales, drafter = _pair("reopen")
    oid = seed_erp_order("CONFIRM", sales=sales, drafter=drafter, quests=[confirm_quest_open()],
                         **confirmed_drawing_sd(drawing_status="TRANSFERRED"))
    login_as(client, drafter)

    resp = _approve(client, oid)

    assert resp.status_code == 409, resp.get_json()
    assert resp.get_json()["code"] == "DRAWING_STATUS"


def test_hotfix_line_is_not_counted(client):
    sales, drafter = _pair("hotfix")
    sd = confirmed_drawing_sd()
    for entry in sd["drawing_transfer_history"]:
        if entry.get("final_upload"):
            entry["hotfix"] = True
    oid = seed_erp_order("CONFIRM", sales=sales, drafter=drafter, quests=[confirm_quest_open()], **sd)
    login_as(client, drafter)

    _assert_final_blocked(_approve(client, oid), oid)


def test_sales_actor_still_forbidden(client):
    sales, drafter = _pair("salesx")
    oid = seed_erp_order("CONFIRM", sales=sales, drafter=drafter, quests=[confirm_quest_open()], **_sd_without_final())
    login_as(client, sales)

    resp = _approve(client, oid)

    assert resp.status_code == 403, resp.get_json()
    assert reload_order(oid).erp_stage_code == "CONFIRM"


def test_progress_counts_only_current_final_keys():
    sd = confirmed_drawing_sd()
    assert final_drawing_progress(sd) == {"total": 1, "uploaded": 1, "missing": 0, "ready": True}
    partial = copy.deepcopy(sd)
    partial["drawing_current_files"].append({"key": _SECOND_KEY, "filename": "v2.png"})
    assert final_drawing_progress(partial) == {"total": 2, "uploaded": 1, "missing": 1, "ready": False}
    assert final_drawing_progress(_sd_without_final())["ready"] is False
    assert DEFAULT_DRAWING_KEY in final_upload_keys(sd)


def test_engine_defense_raises_final_drawing_pending(app):
    sales, drafter = _pair("engine")
    oid = seed_erp_order("CONFIRM", sales=sales, drafter=drafter, quests=[confirm_quest_completed()],
                         **_sd_without_final())

    with pytest.raises(DrawingGateBlockedError) as exc:
        advance_stage_on_quest_completion(db_session, order_id=oid, actor_user_id=drafter.id,
                                          scope_hash="0" * 64, request_hash="1" * 64, reason="방어선 확인")
    db_session.rollback()

    assert exc.value.error_code == "FINAL_DRAWING_PENDING" and exc.value.status_code == 409
    assert reload_order(oid).erp_stage_code == "CONFIRM"


# --------------------------------------------------------------------------- #
# C. 넘기기 알림 — 영업 담당에게만
# --------------------------------------------------------------------------- #
def test_handover_alerts_sales_assignee_only(client, monkeypatch):
    monkeypatch.setattr("foms.api.quest._finalize_handed_alert", lambda *a, **k: None)
    sales, drafter = _pair("alert")
    factory = seed_user("fh_p_alert", team="PRODUCTION")
    oid = seed_erp_order("CONFIRM", sales=sales, drafter=drafter, quests=[confirm_quest_open()],
                         **confirmed_drawing_sd())
    login_as(client, drafter)

    assert _approve(client, oid).status_code == 200

    rows = _notes(oid, "DRAWING_HANDED_TO_PRODUCTION")
    assert [r.target_user_id for r in rows] == [sales.id]
    assert all(r.target_user_id != factory.id for r in rows)
    assert "생산으로 넘겼어요" in rows[0].message


def test_handover_alert_skipped_when_actor_is_sales_assignee(client, monkeypatch):
    monkeypatch.setattr("foms.api.quest._finalize_handed_alert", lambda *a, **k: None)
    admin = seed_user("fh_a_self", role="ADMIN", team="SALES")
    drafter = seed_user("fh_d_self", team="DRAWING")
    oid = seed_erp_order("CONFIRM", sales=admin, drafter=drafter, quests=[confirm_quest_open()],
                         **confirmed_drawing_sd())
    login_as(client, admin)

    resp = _approve(client, oid)

    assert resp.status_code == 200, resp.get_json()
    assert _notes(oid, "DRAWING_HANDED_TO_PRODUCTION") == []
