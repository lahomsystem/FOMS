"""컨펌 전 도면 한 장 빼기 서버 시험(설계서 2026-12-08-drawing-remove-one-before-confirm).

``POST /api/orders/<id>/drawing/files/remove`` ``{key, reason}``. 허용 상태 · 거절 상태 · 권한 · 사유 · 마지막 한 장 · 없는 key ·
시트와 대기 그림 정리 · 이력 줄 · 전달 취소 뒤에도 빠진 상태 · 알림(사유 포함)을 가른다. 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import itertools
from datetime import date

import pytest
from werkzeug.security import generate_password_hash

import foms.api.drawing.erp_orders_drawing_remove as remove_api
from db import db_session
from foms.services.orders.drawing_remove_one import (
    can_remove_drawing_before_confirm,
    drop_removed,
    removed_keys_since_latest_transfer,
)
from models import DomainSideEffectOutbox, Notification, Order, OrderAttachment, OrderEvent, SecurityLog, User

_n = itertools.count(1)
REASON = "4단 서랍장 취소"


def _user(role="STAFF", team="DRAWING"):
    n = next(_n)
    u = User(username=f"rm1-{n}", password=generate_password_hash("pw"), role=role, team=team,
             name=f"빼기{n}", is_active=True)
    db_session.add(u)
    db_session.commit()
    return u


def _login(client, user):
    with client.session_transaction() as s:
        s["user_id"], s["username"], s["role"] = user.id, user.username, user.role


def _order(status="TRANSFERRED", *, files=2, extra_sd=None, assignees=None):
    o = Order(received_date=date.today().strftime("%Y-%m-%d"), customer_name="빼기고객", phone="010-1",
              address="서울", product="붙박이장", status="DRAWING", manager_name="빼기영업", is_erp_order=True,
              erp_stage_code="DRAWING", structured_data={})
    db_session.add(o)
    db_session.commit()
    keys = [f"orders/{o.id}/drawing_wizard/exports/{i}.png" for i in range(1, files + 1)]
    sd = {
        "parties": {"customer": {"name": "빼기고객"}, "manager": {"name": "빼기영업"}},
        "workflow": {"stage": "DRAWING"},
        "drawing_status": status,
        "drawing_current_files": [{"key": k, "filename": f"{i}.png", "sheet_id": f"s{i}"} for i, k in enumerate(keys, 1)],
        "drawing_transfer_history": [{"action": "TRANSFER", "files": [{"key": k} for k in keys],
                                      "previous_current_files": []}],
    }
    if assignees:
        sd["assignments"] = {"drawing_assignee_user_ids": assignees}
    sd.update(extra_sd or {})
    o.structured_data = sd
    db_session.commit()
    return o.id, keys


def _sd(oid):
    db_session.expire_all()
    return dict(db_session.get(Order, oid).structured_data or {})


def _remove(client, oid, key, reason=REASON, **headers):
    body = {"key": key}
    if reason is not None:
        body["reason"] = reason
    return client.post(f"/api/orders/{oid}/drawing/files/remove", json=body, headers=headers)


@pytest.fixture
def sent(monkeypatch):
    """커밋 뒤 알림 — 채널톡 방 글과 푸시 마무리 호출을 모은다(밖으로 안 나간다)."""
    calls = {"room": [], "finalize": []}
    monkeypatch.setattr(remove_api, "send_drawing_room_message", lambda db, order, text: calls["room"].append(text) or 1)
    monkeypatch.setattr(remove_api, "finalize_drawing_file_removed_alert",
                        lambda db, rows, **_kw: calls["finalize"].append([r.id for r in rows or []]))
    return calls


# ── 허용 · 거절 상태 ─────────────────────────────────────────────────────────

@pytest.mark.parametrize("status", ["TRANSFERRED", "RETURNED"])
def test_허용_상태에서는_한_장이_뺀_도면으로_옮겨진다(client, sent, status):
    _login(client, _user())
    oid, (k1, k2) = _order(status)
    res = _remove(client, oid, k1)
    assert res.status_code == 200, res.get_json()
    data = res.get_json()["data"]
    assert data["removed_key"] == k1 and data["remaining_keys"] == [k2]
    sd = _sd(oid)
    assert [f["key"] for f in sd["drawing_current_files"]] == [k2]
    gone = sd["drawing_excluded_files"]
    assert [f["key"] for f in gone] == [k1] and gone[0]["excluded_reason"] == "removed_before_confirm"
    assert sd["drawing_status"] == status


@pytest.mark.parametrize("status", ["PENDING", "NONE", None])
def test_전달_전_상태는_거절한다(client, sent, status):
    _login(client, _user())
    oid, (k1, _k2) = _order(status)
    before = _sd(oid)
    res = _remove(client, oid, k1)
    assert res.status_code == 409 and res.get_json()["code"] == "DRAWING_REMOVE_WRONG_STATUS"
    assert _sd(oid) == before and sent["room"] == []


def test_확정_뒤에는_거절하고_확정_뒤_제품_취소를_안내한다(client, sent):
    _login(client, _user())
    oid, (k1, _k2) = _order("CONFIRMED")
    before = _sd(oid)
    res = _remove(client, oid, k1)
    body = res.get_json()
    assert res.status_code == 409 and body["code"] == "DRAWING_REMOVE_AFTER_CONFIRM"
    assert "확정 뒤 제품 취소" in body["error"]
    assert _sd(oid) == before and sent["room"] == []


# ── 사유 · key · 마지막 한 장 ────────────────────────────────────────────────

@pytest.mark.parametrize("reason", [None, "", "   "])
def test_사유가_비면_400이고_아무것도_안_바뀐다(client, sent, reason):
    _login(client, _user())
    oid, (k1, _k2) = _order()
    before = _sd(oid)
    res = _remove(client, oid, k1, reason=reason)
    assert res.status_code == 400 and res.get_json()["code"] == "DRAWING_REMOVE_REASON_REQUIRED"
    assert _sd(oid) == before and sent["room"] == []


def test_없는_key는_404다(client, sent):
    _login(client, _user())
    oid, _keys = _order()
    before = _sd(oid)
    res = _remove(client, oid, f"orders/{oid}/drawing_wizard/exports/none.png")
    assert res.status_code == 404 and res.get_json()["code"] == "DRAWING_REMOVE_NOT_FOUND"
    assert _sd(oid) == before


def test_마지막_한_장은_뺄_수_없고_전달_취소를_안내한다(client, sent):
    _login(client, _user())
    oid, (k1,) = _order(files=1)
    before = _sd(oid)
    res = _remove(client, oid, k1)
    body = res.get_json()
    assert res.status_code == 409 and body["code"] == "DRAWING_REMOVE_LAST_ONE" and "전달 취소" in body["error"]
    assert _sd(oid) == before


def test_두_번_누르면_두_번째는_마지막_한_장이라_막힌다(client, sent):
    _login(client, _user())
    oid, (k1, k2) = _order()
    assert _remove(client, oid, k1).status_code == 200
    assert _remove(client, oid, k2).status_code == 409
    assert [f["key"] for f in _sd(oid)["drawing_current_files"]] == [k2]


# ── 권한 ────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("role,team", [("STAFF", "DRAWING"), ("STAFF", "SALES"), ("ADMIN", "ADMIN"), ("MANAGER", "SALES")])
def test_도면팀_영업_관리자는_뺄_수_있다(client, sent, role, team):
    _login(client, _user(role, team))
    oid, (k1, _k2) = _order()
    assert _remove(client, oid, k1).status_code == 200


@pytest.mark.parametrize("role,team", [("STAFF", "PRODUCTION"), ("STAFF", "CONSTRUCTION"), ("VIEWER", "SALES")])
def test_다른_팀과_조회_전용은_403이고_안_바뀐다(client, sent, role, team):
    _login(client, _user(role, team))
    oid, (k1, _k2) = _order()
    before = _sd(oid)
    assert _remove(client, oid, k1).status_code == 403
    assert _sd(oid) == before and sent["room"] == []


def test_로그인_안_하면_401이다(client, sent):
    oid, (k1, _k2) = _order()
    assert _remove(client, oid, k1).status_code == 401


def test_If_Match가_어긋나면_409이고_안_바뀐다(client, sent):
    _login(client, _user())
    oid, (k1, _k2) = _order()
    before = _sd(oid)
    stale = int(db_session.get(Order, oid).mutation_version or 0) + 9
    res = _remove(client, oid, k1, **{"If-Match": str(stale)})
    assert res.status_code == 409
    assert _sd(oid) == before and sent["room"] == []


# ── 시트 · 대기 그림 정리 ────────────────────────────────────────────────────

def _wizard(oid, keys, *, pending_key_for_s1=None, attachment_id=None):
    sheet1 = {"id": "s1", "name": "1"}
    if attachment_id:
        sheet1["attachment_id"] = attachment_id
    return {"drawing_wizard": {
        "updated_at": "2026-01-01 00:00:00",
        "sheets": [sheet1, {"id": "s2", "name": "2"}],
        "pending": {"s1": {"key": pending_key_for_s1 or keys[0], "filename": "1.png"},
                    "s2": {"key": keys[1], "filename": "2.png"}},
    }}


def _outbox_keys():
    rows = db_session.query(DomainSideEffectOutbox).filter_by(effect_type="STORAGE_DELETE").all()
    return {r.payload.get("object_key") for r in rows}


def test_시트와_대기_그림을_함께_지우고_빠진_도면_자기_파일은_지우지_않는다(client, sent):
    _login(client, _user())
    oid, keys = _order()
    o = db_session.get(Order, oid)
    sd = dict(o.structured_data)
    sd.update(_wizard(oid, keys))
    o.structured_data = sd
    db_session.commit()
    assert _remove(client, oid, keys[0]).status_code == 200
    dw = _sd(oid)["drawing_wizard"]
    assert [s["id"] for s in dw["sheets"]] == ["s2"]
    assert list(dw["pending"]) == ["s2"]
    # 열려 있던 마법사의 옛 자동 저장이 stale 로 막히도록 저장 시각이 바뀌어야 한다.
    assert dw["updated_at"] != "2026-01-01 00:00:00"
    assert keys[0] not in _outbox_keys(), "전달 이력이 가리키는 빠진 도면 자기 파일을 삭제 예약했다"


def test_전달_뒤_새로_그린_대기_그림과_도면_탭_첨부는_삭제를_예약한다(client, sent):
    _login(client, _user())
    oid, keys = _order()
    new_key = f"orders/{oid}/drawing_wizard/exports/new1.png"
    att_key = f"orders/{oid}/drawing/att1.png"
    att = OrderAttachment(order_id=oid, filename="att1.png", file_type="image", category="drawing",
                          file_size=1, storage_key=att_key)
    db_session.add(att)
    db_session.commit()
    att_id = att.id
    o = db_session.get(Order, oid)
    sd = dict(o.structured_data)
    sd.update(_wizard(oid, keys, pending_key_for_s1=new_key, attachment_id=att_id))
    o.structured_data = sd
    db_session.commit()
    assert _remove(client, oid, keys[0]).status_code == 200
    out = _outbox_keys()
    assert new_key in out and att_key in out and keys[0] not in out
    db_session.expire_all()
    assert db_session.get(OrderAttachment, att_id) is None


def test_시트_없는_도면을_빼도_마법사_칸은_그대로다(client, sent):
    _login(client, _user())
    oid, keys = _order()
    o = db_session.get(Order, oid)
    sd = dict(o.structured_data)
    sd["drawing_current_files"] = [{"key": k, "filename": f"{i}.png"} for i, k in enumerate(keys, 1)]
    sd["drawing_wizard"] = {"sheets": [{"id": "x"}], "pending": {"x": {"key": f"orders/{oid}/drawing_wizard/exports/x.png"}}}
    o.structured_data = sd
    db_session.commit()
    assert _remove(client, oid, keys[0]).status_code == 200
    dw = _sd(oid)["drawing_wizard"]
    assert [s["id"] for s in dw["sheets"]] == ["x"] and list(dw["pending"]) == ["x"]
    assert _outbox_keys() == set()


# ── 이력 · 기록 ─────────────────────────────────────────────────────────────

def test_이력에_REMOVE_줄이_남고_주문_기록과_보안_기록도_남는다(client, sent):
    user = _user()
    user_id = user.id
    _login(client, user)
    oid, (k1, k2) = _order()
    assert _remove(client, oid, k1).status_code == 200
    sd = _sd(oid)
    row = sd["drawing_transfer_history"][-1]
    assert (row["action"], row["type"], row["key"], row["reason"], row["by_user_id"]) == ("REMOVE", "REMOVE", k1, REASON, user_id)
    assert [f["key"] for f in row["previous_current_files"]] == [k1, k2]
    assert sd["drawing_transfer_history"][0]["action"] == "TRANSFER"
    ev = db_session.query(OrderEvent).filter_by(order_id=oid, event_type="DRAWING_FILE_REMOVED").one()
    assert ev.payload["reason"] == REASON and ev.payload["remaining_keys"] == [k2]
    log = db_session.query(SecurityLog).filter_by(action="DRAWING_FILE_REMOVED", target_id=oid).one()
    assert log.user_id == user_id and REASON in log.message


# ── 전달 취소 ───────────────────────────────────────────────────────────────

def test_빼기_뒤_전달을_취소해도_뺀_도면은_되살아나지_않는다(client, sent):
    """마지막 전달이 한 장(k2)을 더한 것이고 그 전엔 k1 이 있었다. k1 을 뺀 뒤 그 전달을 취소하면 k1 이 되살아나던 길."""
    _login(client, _user("ADMIN", "ADMIN"))
    oid, (k1, k2) = _order()
    o = db_session.get(Order, oid)
    sd = dict(o.structured_data)
    sd["drawing_transfer_history"] = [
        {"action": "TRANSFER", "mode": "APPEND", "files": [{"key": k2}], "previous_current_files": [{"key": k1, "filename": "1.png"}]},
    ]
    o.structured_data = sd
    db_session.commit()
    assert _remove(client, oid, k1).status_code == 200
    res = client.post(f"/api/orders/{oid}/cancel-transfer", json={})
    assert res.status_code == 200, res.get_json()
    after = _sd(oid)
    assert k1 not in [f["key"] for f in after["drawing_current_files"]]
    assert [f["key"] for f in after["drawing_excluded_files"]] == [k1]


def test_대조군_빼지_않고_전달을_취소하면_옛_도면이_그대로_돌아온다(client, sent):
    _login(client, _user("ADMIN", "ADMIN"))
    oid, (k1, k2) = _order()
    o = db_session.get(Order, oid)
    sd = dict(o.structured_data)
    sd["drawing_transfer_history"] = [
        {"action": "TRANSFER", "mode": "APPEND", "files": [{"key": k2}], "previous_current_files": [{"key": k1, "filename": "1.png"}]},
    ]
    o.structured_data = sd
    db_session.commit()
    res = client.post(f"/api/orders/{oid}/cancel-transfer", json={})
    assert res.status_code == 200, res.get_json()
    assert [f["key"] for f in _sd(oid)["drawing_current_files"]] == [k1]


def test_이력_계산은_마지막_전달_뒤의_REMOVE만_센다() -> None:
    history = [
        {"action": "REMOVE", "key": "old"},
        {"action": "TRANSFER"},
        {"action": "REMOVE", "key": "a"},
        {"type": "REMOVE", "key": "b"},
        {"action": "CONFIRM_RECEIPT"},
    ]
    assert removed_keys_since_latest_transfer(history) == {"a", "b"}
    assert removed_keys_since_latest_transfer([{"action": "REMOVE", "key": "z"}]) == {"z"}
    assert removed_keys_since_latest_transfer(None) == set()
    assert drop_removed([{"key": "a"}, {"key": "c"}], {"a"}) == [{"key": "c"}]


# ── 알림 ────────────────────────────────────────────────────────────────────

def test_빼면_도면_담당자와_주문_담당에게_사유가_든_알림이_가고_도면방에도_한_번_보낸다(client, sent):
    actor = _user()
    mate = _user()
    mate_id = mate.id
    _login(client, actor)
    oid, (k1, _k2) = _order(assignees=[actor.id, mate.id])
    assert _remove(client, oid, k1).status_code == 200
    rows = db_session.query(Notification).filter_by(order_id=oid, notification_type="DRAWING_FILE_REMOVED").all()
    assert rows and all(REASON in r.message and "1.png" in r.message for r in rows)
    targets = {r.target_user_id for r in rows if r.target_type == "USER"}
    assert targets == {mate_id}, "지은 사람 본인은 빼고 다른 도면 담당자에게 간다"
    assert any(r.target_type == "ORDER" for r in rows), "주문 담당 영업 몫이 있다"
    assert len(sent["finalize"]) == 1 and set(sent["finalize"][0]) == {r.id for r in rows}
    assert len(sent["room"]) == 1 and REASON in sent["room"][0] and "빼기고객" in sent["room"][0]


def test_막힌_빼기는_알림도_도면방_글도_없다(client, sent):
    _login(client, _user())
    oid, (k1,) = _order(files=1)
    assert _remove(client, oid, k1).status_code == 409
    assert db_session.query(Notification).filter_by(order_id=oid).count() == 0
    assert sent["room"] == [] and sent["finalize"] == []


def test_알림_줄_만들기가_실패해도_빼기는_성공한다(client, sent, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("알림 실패")
    monkeypatch.setattr(remove_api, "apply_drawing_file_removed_alert", boom)
    _login(client, _user())
    oid, (k1, k2) = _order()
    assert _remove(client, oid, k1).status_code == 200
    assert [f["key"] for f in _sd(oid)["drawing_current_files"]] == [k2]


def test_스테이징_같은_비운영에서는_채널톡을_보내지_않는다(monkeypatch):
    from foms.services.notifications import drawing_file_removed as mod
    import foms.services.cs_agent.memo as memo
    monkeypatch.setattr(memo, "is_production", lambda: False)
    assert mod.send_drawing_room_message(db_session, db_session.get(Order, 1) or object(), "글") == 0


# ── 단추 판정 ───────────────────────────────────────────────────────────────

def test_단추_판정은_상태_장수_권한을_모두_본다():
    drafter = _user("STAFF", "DRAWING")
    prod = _user("STAFF", "PRODUCTION")
    oid, _keys = _order()
    order = db_session.get(Order, oid)
    assert can_remove_drawing_before_confirm(drafter, order) is True
    assert can_remove_drawing_before_confirm(prod, order) is False
    assert can_remove_drawing_before_confirm(None, order) is False
    one_id, _ = _order(files=1)
    assert can_remove_drawing_before_confirm(drafter, db_session.get(Order, one_id)) is False
    done_id, _ = _order("CONFIRMED")
    assert can_remove_drawing_before_confirm(drafter, db_session.get(Order, done_id)) is False
    early_id, _ = _order("PENDING")
    assert can_remove_drawing_before_confirm(drafter, db_session.get(Order, early_id)) is False


def test_푸시_유형이_등록돼_있고_잠금_화면_글에_사유가_없다():
    from foms.services.notifications import push_sender as ps
    assert "DRAWING_FILE_REMOVED" in ps._DEFAULT_P1_TYPES
    assert ps._generic_title(False, "DRAWING_FILE_REMOVED") == "도면 한 장 빠짐"
    assert "사유" not in ps._generic_body(False, "DRAWING_FILE_REMOVED")


@pytest.fixture
def freelancer(monkeypatch):
    """켜진 프리랜서 영업 한 명 — 프리랜서 설정 대신 판정 함수만 이 사람에게 참을 돌려준다."""
    import foms.services.orders.order_mutation_policy as policy

    uid = _user("STAFF", "SALES").id
    real = policy._is_active_freelancer
    monkeypatch.setattr(policy, "_is_active_freelancer",
                        lambda u, role: getattr(u, "id", None) == uid or real(u, role))
    return uid


def test_프리랜서는_남의_주문에서_뺄_수_없고_단추도_안_보인다(client, sent, freelancer):
    oid, keys = _order()
    _login(client, db_session.get(User, freelancer))
    res = _remove(client, oid, keys[0])
    assert res.status_code == 403
    assert res.get_json()["code"] == "DRAWING_REMOVE_NOT_MY_ORDER"
    assert len(_sd(oid)["drawing_current_files"]) == 2
    assert can_remove_drawing_before_confirm(db_session.get(User, freelancer), db_session.get(Order, oid)) is False


def test_프리랜서는_자기_주문에서는_뺄_수_있다(client, sent, freelancer):
    from models import OrderFreelancerLink

    oid, keys = _order()
    db_session.add(OrderFreelancerLink(order_id=oid, user_id=freelancer, relation="CREATOR"))
    db_session.commit()
    assert can_remove_drawing_before_confirm(db_session.get(User, freelancer), db_session.get(Order, oid)) is True
    _login(client, db_session.get(User, freelancer))
    res = _remove(client, oid, keys[0])
    assert res.status_code == 200, res.get_json()
    assert [f["key"] for f in _sd(oid)["drawing_current_files"]] == [keys[1]]


def test_작업실_기록_줄에_뺀_사람과_사유가_실린다(client, sent):
    oid, keys = _order()
    _login(client, _user())
    assert _remove(client, oid, keys[0]).status_code == 200
    row = _sd(oid)["drawing_transfer_history"][-1]
    assert row["by_user_name"] and REASON in row["note"] and "1.png" in row["note"]
