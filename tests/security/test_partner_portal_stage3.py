"""PARTNER-03: 협력사 3단계 — 로고 · 도면 OK(→생산) · 수정 요청 · AS 접수 계약.

스펙 docs/specs/2026-10-08-partner-portal_SPEC.md §13 · §14. 공용 준비물은 partner_fixtures.py.
"""
from __future__ import annotations

import io


from db import db_session
from models import Order, OrderAttachment, PartnerOrg, User
from tests.security.partner_fixtures import (  # noqa: F401 — pytest fixture 재노출
    _user,
    _client,
    _create,
    _to_confirm,
    _to_stage,
    hand_over,
    fake_storage,
    logo_storage,
    quiet_push,
    world,
)
# --------------------------------------------------------------------------
# 3단계 — 협력사 로고
# --------------------------------------------------------------------------
def test_wizard_logo_partner_none_and_ours_unchanged(app, world, logo_storage):
    from foms.services.drawing_wizard_defaults import build_wizard_defaults

    partner_id = _create(app, world["partner_a"]).get_json()["data"]["order_id"]
    partner_order = db_session.get(Order, partner_id)
    assert build_wizard_defaults(partner_order, partner_order.structured_data, None)["logo"] == "none"

    admin = _client(app, db_session.get(User, world["admin"]))
    resp = admin.post(f"/admin/partners/{world['org_a']}/logo",
                      data={"logo": (io.BytesIO(b"\x89PNG-logo"), "logo.png")},
                      content_type="multipart/form-data")
    assert resp.status_code == 302
    db_session.expire_all()
    partner_order = db_session.get(Order, partner_id)
    assert build_wizard_defaults(partner_order, partner_order.structured_data, None)["logo"] == "partner"
    # 대조군: 우리 주문은 예전 규칙 그대로(하우드).
    ours = Order(received_date="2026-10-08", customer_name="c", phone="0", address="a", product="p",
                 structured_data={"parties": {"manager": {"name": "영업김"}}})
    db_session.add(ours)
    db_session.commit()
    assert build_wizard_defaults(ours, ours.structured_data, None)["logo"] == "haud"

    staff = _client(app, db_session.get(User, world["staff"]))
    got = staff.get(f"/api/partner/orders/{partner_order.id}/logo")
    assert got.status_code == 200 and got.data == b"\x89PNG-logo" and got.mimetype == "image/png"
    assert staff.get(f"/api/partner/orders/{ours.id}/logo").status_code == 404
    assert admin.get(f"/admin/partners/{world['org_a']}/logo").status_code == 200


def test_admin_logo_rejects_non_images(app, world, logo_storage):
    admin = _client(app, db_session.get(User, world["admin"]))
    admin.post(f"/admin/partners/{world['org_a']}/logo",
               data={"logo": (io.BytesIO(b"x"), "logo.exe")}, content_type="multipart/form-data")
    assert db_session.get(PartnerOrg, world["org_a"]).logo_storage_key is None
    assert logo_storage.files == {}


# --------------------------------------------------------------------------
# 3단계 — 협력사 제작 요청(이대로 만들어 주세요) → 도면팀 최종 도면 → 생산
# --------------------------------------------------------------------------
def test_partner_approve_waits_for_final_drawing_then_drawing_team_hands_over(app, world):
    """제작을 요청해도 바로 생산으로 가지 않는다. 도면팀이 최종 도면을 올리고 넘겨야 간다."""
    from models import Notification, SecurityLog

    order_id = _create(app, world["partner_a"]).get_json()["data"]["order_id"]
    _to_confirm(order_id)
    client = _client(app, db_session.get(User, world["partner_a"]))
    page = client.get(f"/partner/orders/{order_id}").get_data(as_text=True)
    assert "final.pdf" in page and "이대로 만들어 주세요" in page

    resp = client.post(f"/api/partner/orders/{order_id}/approve-drawing", json={"idempotency_key": "k1"})
    assert resp.status_code == 200, resp.get_json()
    db_session.expire_all()
    order = db_session.get(Order, order_id)
    sd = order.structured_data
    assert order.erp_stage_code == "CONFIRM" and sd["drawing_status"] == "CONFIRMED"
    assert sd["blueprint"]["customer_confirmed"] is True
    quest = next(q for q in sd["quests"] if q.get("stage") in ("고객컨펌", "CONFIRM"))
    assert quest["status"] == "COMPLETED" and quest["assignee_approval"]["approved_by"] == world["partner_a"]
    log = db_session.query(SecurityLog).filter(SecurityLog.action == "PARTNER_DRAWING_APPROVED").one()
    assert log.target_id == order_id and log.detail["final_drawing_keys"] == [f"orders/{order_id}/drawing/final.pdf"]
    note = db_session.query(Notification).filter_by(order_id=order_id, notification_type="DRAWING_CUSTOMER_CONFIRMED").one()
    assert note.target_team == "DRAWING" and "최종 도면을 올리고 생산으로 넘겨 주세요" in note.message

    # 협력사 화면: 내 차례에서 빠지고, 저희가 최종 도면을 올리는 중이라고 보인다.
    page = client.get(f"/partner/orders/{order_id}").get_data(as_text=True)
    assert "이대로 만들어 주세요</button>" not in page and "최종 도면 올리는 중" in page
    assert "</i> 도면 1장" in page and "</i> 최종 도면" not in page and page.count("이대로 만들어 주세요") >= 1
    board = client.get("/partner?view=orders").get_data(as_text=True)
    assert "최종 도면 작업 중" in board and "도면 확인 대기 1" not in board
    assert f'data-pp-order-id="{order_id}"' not in client.get("/partner?turn=1").get_data(as_text=True)
    again = client.post(f"/api/partner/orders/{order_id}/approve-drawing", json={})
    assert again.status_code == 409 and "이미 제작을 요청했습니다" in again.get_json()["error"]

    # 최종 도면이 없으면 못 넘긴다.
    drafter = _client(app, _user(team="DRAWING", name="도면정"))
    blocked = drafter.post(f"/api/orders/{order_id}/quest/approve", json={})
    assert blocked.status_code == 409 and blocked.get_json()["code"] == "FINAL_DRAWING_PENDING"

    done = hand_over(app, order_id)
    assert done.status_code == 200 and done.get_json()["auto_transitioned"] is True, done.get_json()
    db_session.expire_all()
    assert db_session.get(Order, order_id).erp_stage_code == "PRODUCTION"
    page = client.get(f"/partner/orders/{order_id}").get_data(as_text=True)
    assert "생산 중" in page and "최종 도면 올림" in page
    assert "</i> 최종 도면 1장" in page and "10-29 19:00 올라옴" in page


def test_drawing_team_cannot_hand_over_before_partner_approves(app, world):
    order_id = _create(app, world["partner_a"]).get_json()["data"]["order_id"]
    _to_confirm(order_id)
    blocked = hand_over(app, order_id)
    assert blocked.status_code == 409 and "이대로 만들어 주세요" in blocked.get_json()["message"]
    db_session.expire_all()
    assert db_session.get(Order, order_id).erp_stage_code == "CONFIRM"


def test_revision_after_approve_needs_partner_approval_again(app, world, fake_storage, quiet_push):
    order_id = _create(app, world["partner_a"]).get_json()["data"]["order_id"]
    _to_confirm(order_id)
    client = _client(app, db_session.get(User, world["partner_a"]))
    assert client.post(f"/api/partner/orders/{order_id}/approve-drawing", json={}).status_code == 200
    assert client.post(f"/api/partner/orders/{order_id}/revision", data={"note": "손잡이 위치 변경"}).status_code == 200
    db_session.expire_all()
    assert db_session.get(Order, order_id).structured_data["blueprint"]["customer_confirmed"] is False
    _to_confirm(order_id)  # 고친 도면을 받아 다시 확정
    assert hand_over(app, order_id).status_code == 409
    assert client.post(f"/api/partner/orders/{order_id}/approve-drawing", json={}).status_code == 200
    assert hand_over(app, order_id).status_code == 200


def test_partner_approve_refused_when_not_ready_or_not_own(app, world):
    order_id = _create(app, world["partner_a"]).get_json()["data"]["order_id"]
    a = _client(app, db_session.get(User, world["partner_a"]))
    b = _client(app, db_session.get(User, world["partner_b"]))
    # 아직 실측 단계
    assert a.post(f"/api/partner/orders/{order_id}/approve-drawing", json={}).status_code == 409
    # 도면 확인 단계지만 도면이 확정 전(수정 요청됨)
    _to_confirm(order_id, drawing_status="RETURNED")
    assert "이대로 만들어 주세요" not in a.get(f"/partner/orders/{order_id}").get_data(as_text=True)
    assert a.post(f"/api/partner/orders/{order_id}/approve-drawing", json={}).status_code == 409
    # 다른 협력사
    _to_confirm(order_id)
    assert b.post(f"/api/partner/orders/{order_id}/approve-drawing", json={}).status_code == 404
    db_session.expire_all()
    assert db_session.get(Order, order_id).erp_stage_code == "CONFIRM"


# --------------------------------------------------------------------------
# 3단계 — 협력사 수정 요청 · AS 접수
# --------------------------------------------------------------------------
def test_partner_revision_request_returns_drawing_to_drawing_team(app, world, fake_storage, quiet_push):
    from models import Notification

    order_id = _create(app, world["partner_a"]).get_json()["data"]["order_id"]
    _to_confirm(order_id)
    client = _client(app, db_session.get(User, world["partner_a"]))
    assert "수정 요청 보내기" in client.get(f"/partner/orders/{order_id}").get_data(as_text=True)
    resp = client.post(f"/api/partner/orders/{order_id}/revision",
                       data={"note": "문 손잡이 위치 변경", "photos": (io.BytesIO(b"img"), "ref.jpg")},
                       content_type="multipart/form-data")
    assert resp.status_code == 200, resp.get_json()
    db_session.expire_all()
    sd = db_session.get(Order, order_id).structured_data
    last = sd["drawing_transfer_history"][-1]
    assert sd["drawing_status"] == "RETURNED"
    assert last["action"] == "REQUEST_REVISION" and "(협력사)" in last["by_user_name"]
    assert last["files_count"] == 1 and last["files"][0]["key"].startswith(f"orders/{order_id}/drawing_gateway/revisions/")
    assert last["target_drawing_keys"] == [f"orders/{order_id}/drawing/final.pdf"]
    note = db_session.query(Notification).filter(Notification.notification_type == "DRAWING_REVISION").one()
    assert note.target_team == "DRAWING" and "문 손잡이" in note.message
    page = client.get(f"/partner/orders/{order_id}").get_data(as_text=True)
    assert "이대로 만들어 주세요" not in page and "수정 요청 보내기" not in page


def test_partner_revision_refusals(app, world, fake_storage, quiet_push):
    order_id = _create(app, world["partner_a"]).get_json()["data"]["order_id"]
    a = _client(app, db_session.get(User, world["partner_a"]))
    b = _client(app, db_session.get(User, world["partner_b"]))
    assert a.post(f"/api/partner/orders/{order_id}/revision", data={"note": "x"}).status_code == 409  # 도면 전 단계
    _to_confirm(order_id)
    assert a.post(f"/api/partner/orders/{order_id}/revision", data={"note": " "}).status_code == 400
    assert b.post(f"/api/partner/orders/{order_id}/revision", data={"note": "x"}).status_code == 404
    db_session.expire_all()
    assert db_session.get(Order, order_id).structured_data["drawing_status"] == "CONFIRMED"


def test_partner_as_register_opens_cycle_with_photo(app, world, fake_storage):
    order_id = _create(app, world["partner_a"]).get_json()["data"]["order_id"]
    client = _client(app, db_session.get(User, world["partner_a"]))
    assert client.post(f"/api/partner/orders/{order_id}/as", data={"content": "x"}).status_code == 409  # 시공 전
    _to_stage(order_id, "COMPLETED")
    assert f'data-pp-as-open="/api/partner/orders/{order_id}/as"' in client.get(f"/partner/orders/{order_id}").get_data(as_text=True)
    resp = client.post(f"/api/partner/orders/{order_id}/as",
                       data={"content": "문짝 처짐", "photos": (io.BytesIO(b"img"), "as.jpg")},
                       content_type="multipart/form-data")
    body = resp.get_json()
    assert resp.status_code == 200 and body["data"]["photos"] == 1, body
    db_session.expire_all()
    order = db_session.get(Order, order_id)
    assert order.as_axis_status == "RECEIVED"
    logs = order.structured_data["shipment"]["as_log"]
    reception = next(e for e in logs if e.get("type") == "reception")
    assert reception["text"] == "문짝 처짐" and "(협력사)" in reception["by"]
    att = db_session.query(OrderAttachment).filter(OrderAttachment.order_id == order_id,
                                                   OrderAttachment.category == "as").one()
    assert att.as_log_id == reception["id"] and att.storage_key.startswith(f"orders/{order_id}/as/")
    # 진행 중인 AS 가 있으면 새로 열지 않는다.
    again = client.post(f"/api/partner/orders/{order_id}/as", data={"content": "또"})
    assert again.status_code == 409
    detail = client.get(f"/partner/orders/{order_id}").get_data(as_text=True)
    assert "진행 중인 AS" in detail and '<span class="pp-stage">AS 진행 중' in detail
    assert "AS 진행 중" in client.get("/partner").get_data(as_text=True)


def test_partner_as_register_stores_sanitized_reception_text(app, world):
    """협력사 접수 본문도 본사 접수 정본(register_as_from_payload)의 정리를 지난다(2026-11-13)."""
    from foms.services.as_content_safety import sanitize_as_content_html

    order_id = _create(app, world["partner_a"]).get_json()["data"]["order_id"]
    _to_stage(order_id, "COMPLETED")
    raw = "<x-claude-test>CLAUDE-TEST-협력사 접수</x-claude-test> <b>문짝</b> 처짐"
    client = _client(app, db_session.get(User, world["partner_a"]))
    resp = client.post(f"/api/partner/orders/{order_id}/as", data={"content": raw})
    assert resp.status_code == 200, resp.get_json()
    reception_id = resp.get_json()["data"]["reception_log_id"]
    db_session.expire_all()
    logs = db_session.get(Order, order_id).structured_data["shipment"]["as_log"]
    reception = next(e for e in logs if e.get("id") == reception_id)
    assert reception["type"] == "reception"
    assert reception["text"] == sanitize_as_content_html(raw)
    assert "x-claude-test" not in reception["text"] and "CLAUDE-TEST-협력사 접수" in reception["text"]


def test_partner_as_other_org_refused(app, world, fake_storage):
    order_id = _create(app, world["partner_a"]).get_json()["data"]["order_id"]
    _to_stage(order_id, "COMPLETED")
    b = _client(app, db_session.get(User, world["partner_b"]))
    assert b.post(f"/api/partner/orders/{order_id}/as", data={"content": "x"}).status_code == 404
    db_session.expire_all()
    assert db_session.get(Order, order_id).as_axis_status is None


# --------------------------------------------------------------------------
# 마무리 — 협력사 주문 발주사 잠금
# --------------------------------------------------------------------------
def test_staff_form_cannot_change_partner_orderer():
    from foms.services.orders.structured_form_projection import lock_server_owned_keys

    old = {"source": "PARTNER", "partner_intake": {"memo": "원문"},
           "parties": {"orderer": {"name": "가나가구"}, "customer": {"name": "홍"}}}
    new = {"source": "", "partner_intake": {"memo": "고침"},
           "parties": {"orderer": {"name": "하우드"}, "customer": {"name": "홍길동"}}}
    ignored = lock_server_owned_keys(old, new)
    assert new["parties"]["orderer"] == {"name": "가나가구"}
    assert new["source"] == "PARTNER" and new["partner_intake"] == {"memo": "원문"}
    assert new["parties"]["customer"] == {"name": "홍길동"}  # 다른 칸은 그대로 고칠 수 있다
    assert "parties.orderer" in ignored

    # 대조군: 우리 주문은 발주사를 바꿀 수 있다.
    ours_old = {"parties": {"orderer": {"name": "하우드"}}}
    ours_new = {"parties": {"orderer": {"name": "라홈"}}}
    lock_server_owned_keys(ours_old, ours_new)
    assert ours_new["parties"]["orderer"] == {"name": "라홈"}


def test_new_partner_order_notifies_drawing_and_cs(app, world):
    from foms.services.notifications.recipients import resolve_recipients_for_notification
    from models import Notification

    order_id = _create(app, world["partner_a"]).get_json()["data"]["order_id"]
    notes = db_session.query(Notification).filter(Notification.order_id == order_id,
                                                  Notification.notification_type == "PARTNER_ORDER_CREATED").all()
    # 저장하면 바로 도면 단계 — 도면팀(작업 시작)과 CS(협력사 창구, 확인용)에 1건씩(사용자 2026-10-28).
    assert sorted(n.target_team for n in notes) == ["CS", "DRAWING"]
    assert "도면 작업을 시작해 주세요" in next(n for n in notes if n.target_team == "DRAWING").message
    note = next(n for n in notes if n.target_team == "CS")
    ids = {uid for uid, _ in resolve_recipients_for_notification(db_session, note)}
    assert world["staff"] in ids  # world 의 staff 는 CS 팀
    # 담당(협력사 직원)도, 영업 직원도 받지 않는다 — 우리 쪽은 CS 가 챙긴다(스펙 §16).
    assert world["sales"] not in ids
    assert world["partner_a"] not in ids and world["partner_b"] not in ids
    assert "가나가구" in note.message
