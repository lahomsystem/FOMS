"""생산 '바뀐 것' — 생산 안에서 단계만 옮겨도(제작 완료 · 완료 취소 · 수정 제작) 그 전에 들어온 변경이 남는다(사장님 답 205, 2026-12-02).

설계서 ``docs/specs/2026-12-02-production-changes-entered-at_SPEC.md`` — 갈래 가(이미 있는 기록으로 다시 셈) · 여쭐 것 2 의 가(기록 없는
옛 주문은 확실한 흔적부터만).

옛 판정은 '생산으로 넘어온 때'를 컨펌 진입 ``STAGE_CHANGED`` 가 없으면 ``erp_stage_updated_at``(마지막 단계 쓰기 시각)으로 읽었다. 보통 길
(도면 수령 확정 → 고객 컨펌)은 ``DRAWING_RECEIPT_CONFIRMED`` 만 남겨 늘 그쪽으로 떨어졌고, 제작 완료 · 완료 취소 · 수정 제작이 그 값을
밀면 그 전에 들어온 재전달 · 수정 요청 · 시공일 변경이 '바뀐 것'과 '확인한 것'에서 모두에게 한꺼번에 사라졌다.

이 파일은 실제 쓰기 길(전이 엔진 · 제작 완료 · 완료 취소 · 수정 제작 · 강제 단계 변경 · 시공일 빠른 수정 · 도면 바로 반영 · 영업 수정
요청 · [확인했어요])로 주문을 움직이고, 단계를 옮길 때마다 ``erp_stage_updated_at`` 이 정말 밀렸는지 준비물에서 단언한다(예전 시험이
이 값을 그대로 두어 결함을 못 잡았다). 시계는 한 시각에 세워 두고 걸음마다 옮긴다(sleep 없음).

대조군: 고객 컨펌을 기다리던 동안 바뀐 것 · 생산에 들어오기 전 것은 안쪽 이동 뒤에도 안 보인다(D22). 확인한 사람에게는 그 뒤 것만 알린다.
생산 → 컨펌 → 다시 생산이면 새로 넘어온 뒤 것만. 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import datetime
from types import SimpleNamespace

import pytest
from sqlalchemy import event
from werkzeug.security import generate_password_hash

import foms.api.production.orders as production_api
from db import db_session
from foms.api.orders import field_update
from foms.services.datetime_kst import get_today_kst
from foms.services.orders import order_transition_service, stage_override
from foms.services.orders.drawing_receipt_command import DRAWING_RECEIPT_CONFIRM
from foms.services.orders.order_transition_service import transition_order
from foms.services.production import complete_order, start_run
from foms.services.production.change_tag import REVISION_REQUEST_LABEL
from foms.services.production_change_alerts import collect_production_change_alerts, compute_window_start
from foms.services.production_home_read_model import build_production_home
from models import Order, OrderAttachment, OrderEvent, User

from tests.support import drawing_handoff_paths as handoff
from tests.support import production_words_factory as factory_words
from tests.support.production_steps_paths import patch_clock
from tests.support import order_field_paths
from tests.support import order_stage_paths
from tests.support.drawing_confirm_paths import patch_target

T0 = datetime.datetime(2026, 11, 30, 0, 0, 0)
_H = "c" * 64
DATE = "시공일 변경"
HOTFIX = f"{factory_words.DRAWING_CHANGED}(바로 반영)"
IN_PRODUCTION = [DATE, HOTFIX, REVISION_REQUEST_LABEL]


def _t(minutes: int) -> datetime.datetime:
    return T0 + datetime.timedelta(minutes=minutes)


def _day(offset: int) -> str:
    return (get_today_kst() + datetime.timedelta(days=offset)).isoformat()


class _Clock:
    at = T0


def _new_clocks() -> list:
    """스위치를 켜면 새 코드가 시각을 읽는 자리. 끄면 위의 옛 모듈을 다시 가리킨다."""
    return [order_stage_paths.patch_target("transition_clock"), order_stage_paths.patch_target("override_clock"),
            order_field_paths.patch_target("transition_clock"), order_field_paths.patch_target("status_clock"), order_field_paths.patch_target("writer_clock")]


@pytest.fixture
def clock(monkeypatch):
    """단계 쓰기 · 도면 이력 · 이벤트가 읽는 시계를 한 시각에 세운다(``clock.at`` 을 바꾸면 그때부터 그 시각).

    이벤트 시각 기본값(칸 ``default``)은 바꿔 끼워도 붙들린 INSERT 가 안 먹어서 넣기 직전(``before_insert``)에 적는다
    (``test_production_change_same_tick_1128`` 과 같은 방법).
    """
    held = _Clock()
    for module in (order_transition_service, stage_override, field_update, production_api, complete_order, start_run):
        monkeypatch.setattr(module, "now_utc_naive", lambda: held.at)
    patch_clock(monkeypatch, lambda: held.at)
    for target in _new_clocks():
        monkeypatch.setattr(*target, lambda: held.at)
    monkeypatch.setattr(*patch_target("revision_now"), lambda: held.at)
    monkeypatch.setattr(*handoff.patch_target("transfer_now"), lambda: held.at)
    monkeypatch.setattr(*handoff.patch_target("cancel_now"), lambda: held.at)
    monkeypatch.setattr(*handoff.patch_target("check_now"), lambda: held.at)

    def _stamp(_mapper, _connection, target) -> None:
        if target.created_at is None:
            target.created_at = held.at

    event.listen(OrderEvent, "before_insert", _stamp)
    yield held
    event.remove(OrderEvent, "before_insert", _stamp)


@pytest.fixture
def quiet(monkeypatch):
    """실시간 알림 · 폰 알림을 끈다(발송 없음)."""
    monkeypatch.setattr(*handoff.patch_target("transfer_emit"), lambda *a, **k: None)
    monkeypatch.setattr(*handoff.patch_target("cancel_emit"), lambda *a, **k: None)
    monkeypatch.setattr(*patch_target("revision_emit"), lambda *a, **k: None)
    monkeypatch.setattr(*patch_target("revision_enqueue_push"), lambda *a, **k: None)
    monkeypatch.setattr("foms.services.notifications.realtime_notifications.emit_erp_notification_to_users",
                        lambda *a, **k: None)
    monkeypatch.setattr("foms.services.notifications.push_sender.enqueue_push_for_notification", lambda *a, **k: None)


def _user(username: str, name: str, *, team: str | None, role: str = "STAFF", lead: bool | None = None) -> SimpleNamespace:
    user = User(username=f"ea_{username}", password=generate_password_hash("x"), role=role, team=team, name=name,
                is_active=True, production_lead=lead)
    db_session.add(user)
    db_session.commit()
    return SimpleNamespace(id=user.id, username=user.username, role=role, name=name)


@pytest.fixture
def who():
    return SimpleNamespace(
        admin=_user("admin", "한관리", team=None, role="ADMIN"), sales=_user("sales", "나영업", team="SALES", role="MANAGER"),
        drawer=_user("drawer", "김도면", team="DRAWING"), lead=_user("lead", "박반장", team="PRODUCTION", lead=True),
        floor=_user("floor", "최재단", team="PRODUCTION"),
    )


def _login(client, user: SimpleNamespace) -> None:
    with client.session_transaction() as sess:
        sess["user_id"], sess["username"], sess["role"] = user.id, user.username, user.role


def _order(who: SimpleNamespace, stage: str, *, stage_at: datetime.datetime) -> int:
    """확정 도면 한 장 · 시공일 내일인 주문. ``stage_at`` = 지금 단계를 쓴 때(``erp_stage_updated_at`` · ``workflow.stage_updated_at``).

    시공일은 처음 넣을 때 같이 적는다 — 나중에 적으면 그 쓰기가 시공일 변경 사건(빈 값 → 날짜)을 남긴다.
    """
    sd = {
        "parties": {"customer": {"name": "가나다"}, "manager": {"name": "나영업"}},
        "workflow": {"stage": stage, "stage_updated_at": stage_at.isoformat()},
        "schedule": {"construction": {"date": _day(1)}},
        "items": [{"product_name": "거실장", "spec_width": "3100"}],
        "drawing_status": "CONFIRMED",
        "assignments": {"drawing_assignee_user_ids": [who.drawer.id], "sales_assignee_user_ids": [who.sales.id]},
    }
    order = Order(received_date=_day(-20), customer_name="가나다", phone="010-0000-0000", address="가짜시", product="거실장",
                  status=stage, manager_name="나영업", is_erp_order=True, erp_stage_code=stage, structured_data=sd,
                  erp_construction_date=_day(1), erp_stage_updated_at=stage_at)
    db_session.add(order)
    db_session.commit()
    files = [{"key": f"orders/{order.id}/drawing_gateway/final1.png", "filename": "final1.png"}]
    order.structured_data = {**sd, "drawing_current_files": files, "drawing_transfer_history": [
        {"action": "TRANSFER", "by_user_id": who.drawer.id, "transferred_at": "2026-11-20 00:00:00", "files": files},
        {"action": "CONFIRM_RECEIPT", "by_user_id": who.sales.id, "at": "2026-11-20 01:00:00", "files": files},
    ]}
    db_session.add(OrderAttachment(order_id=order.id, filename="final1.png", file_type="image", category="drawing",
                                   storage_key=files[0]["key"], user_id=who.drawer.id, file_size=1))
    db_session.commit()
    oid = order.id
    assert not db_session.query(OrderEvent).filter_by(order_id=oid).count()  # 준비물 — 사건 없이 시작한다
    return oid


# --------------------------------------------------------------------------- #
# 실제 쓰기 길 — 걸음마다 시계를 옮긴다
# --------------------------------------------------------------------------- #
def _engine(clock, oid: int, actor: SimpleNamespace, command: str, from_stage: str, to_stage: str, at: datetime.datetime) -> None:
    clock.at = at
    transition_order(db_session, command_id=command, order_id=oid, actor_user_id=actor.id, expected_from=from_stage,
                     target_value=to_stage, scope_hash=_H, request_hash=_H, drawing_gate_waived=True, now=at)
    db_session.commit()


def _post(client, clock, user: SimpleNamespace, at: datetime.datetime, url: str, body: dict) -> dict:
    clock.at = at
    _login(client, user)
    res = client.post(url, json=body)
    assert res.status_code == 200, (url, res.get_data(as_text=True))
    return res.get_json()


def _date_change(client, clock, who, oid: int, at: datetime.datetime, to: str) -> None:
    _post(client, clock, who.admin, at, "/api/update_order_field", {"order_id": oid, "field": "scheduled_date", "value": to})


def _hotfix(client, clock, who, oid: int, at: datetime.datetime, name: str) -> None:
    current = _sd(oid)["drawing_current_files"][0]["key"]
    body = {"files": [{"key": f"orders/{oid}/drawing_wizard/exports/{name}", "filename": name, "replace_of": current}],
            "note": "치수 고침"}
    assert _post(client, clock, who.drawer, at, f"/api/orders/{oid}/transfer-drawing", body).get("hotfix") is True


def _revision(client, clock, who, oid: int, at: datetime.datetime, note: str) -> None:
    current = _sd(oid)["drawing_current_files"][0]["key"]
    _post(client, clock, who.sales, at, f"/api/orders/{oid}/request-revision", {"note": note, "target_drawing_keys": [current]})


def _check(client, clock, who, oid: int, at: datetime.datetime, asked: datetime.datetime) -> None:
    """도면팀이 수정 요청을 '반영 완료'로 표시한다(그래야 다음 수정본을 보낼 수 있다)."""
    _post(client, clock, who.drawer, at, f"/api/orders/{oid}/request-revision-check",
          {"request_at": asked.strftime("%Y-%m-%d %H:%M:%S"), "checked": True})


def _ack(client, clock, user, oid: int, at: datetime.datetime) -> None:
    _post(client, clock, user, at, f"/api/orders/{oid}/production/change-ack", {})


_OVERRIDE = {"admin_override": True, "override_reason": "시험 — 안쪽 이동"}  # 검수 전 제작 완료 · 수정 중 도면의 수정 제작을 관리자가 뚫는다


def _complete(client, clock, who, oid: int, at: datetime.datetime) -> None:
    _post(client, clock, who.admin, at, f"/api/orders/{oid}/production/complete", dict(_OVERRIDE))
    _assert_stage(oid, "CONSTRUCTION", at)


def _uncomplete(client, clock, who, oid: int, at: datetime.datetime) -> None:
    _post(client, clock, who.admin, at, f"/api/orders/{oid}/production/uncomplete", {})
    _assert_stage(oid, "PRODUCTION", at)


def _rework(client, clock, who, oid: int, at: datetime.datetime) -> None:
    keys = [_sd(oid)["drawing_current_files"][0]["key"]]
    _post(client, clock, who.admin, at, f"/api/orders/{oid}/production/rework", {"keys": keys, "reason": "문짝 다시", **_OVERRIDE})
    _assert_stage(oid, "PRODUCTION", at)


def _override(client, clock, who, oid: int, at: datetime.datetime, to_stage: str) -> None:
    _post(client, clock, who.admin, at, f"/api/orders/{oid}/workflow/stage-override",
          {"to_stage": to_stage, "reason": "시험 — 컨펌으로 되돌림", "confirm": True})
    _assert_stage(oid, to_stage, at)


# --------------------------------------------------------------------------- #
# 읽기
# --------------------------------------------------------------------------- #
def _sd(oid: int) -> dict:
    db_session.expire_all()
    return db_session.get(Order, oid).structured_data


def _assert_stage(oid: int, stage: str, at: datetime.datetime) -> None:
    """준비물 확인 — 단계가 옮겨졌고 ``erp_stage_updated_at`` 이 그 쓰기의 때로 정말 밀렸다(옛 시험의 구멍, 설계서 1.4)."""
    db_session.expire_all()
    order = db_session.get(Order, oid)
    assert (order.erp_stage_code, order.erp_stage_updated_at) == (stage, at)


def _changes(oid: int, user: SimpleNamespace | None = None) -> dict:
    db_session.expire_all()
    return collect_production_change_alerts(db_session, [db_session.get(Order, oid)], user.id if user else None)[oid]


def _labels(items: list[dict]) -> list[str]:
    return [i["label"] for i in items]


def _assert_seen(oid: int, who, *, history: list[str], lead_alerts: list[str]) -> None:
    """모두에게 이력 = ``history``, 확인 안 한 사람의 알림 = 이력 전부, 박반장(확인함)의 알림 = ``lead_alerts``."""
    for person in (None, who.floor, who.admin):
        got = _changes(oid, person)
        assert _labels(got["history"]) == _labels(got["alerts"]) == history, person
    lead = _changes(oid, who.lead)
    assert _labels(lead["history"]) == history
    assert _labels(lead["alerts"]) == lead_alerts


def _window(oid: int, user: SimpleNamespace | None = None) -> datetime.datetime | None:
    db_session.expire_all()
    order = db_session.get(Order, oid)
    events = db_session.query(OrderEvent).filter_by(order_id=oid).all()
    return compute_window_start(order, events, user.id if user else None)


# --------------------------------------------------------------------------- #
# 재현 1 — 보통 길(도면 수령 확정 → 고객 컨펌 → 생산): 안쪽 이동 셋을 지나도 생산 중 바뀐 것 셋이 남는다
# --------------------------------------------------------------------------- #
def _usual_order_with_three_changes(client, clock, who) -> int:
    oid = _order(who, "DRAWING", stage_at=_t(-60))
    _engine(clock, oid, who.sales, DRAWING_RECEIPT_CONFIRM, "DRAWING", "CONFIRM", _t(10))
    _date_change(client, clock, who, oid, _t(20), _day(2))              # 컨펌 기다리던 동안 — 안 보여야 한다(D22)
    _revision(client, clock, who, oid, _t(21), "컨펌 중 요청")
    _check(client, clock, who, oid, _t(22), _t(21))
    _engine(clock, oid, who.sales, "CUSTOMER_CONFIRM", "CONFIRM", "PRODUCTION", _t(30))
    _date_change(client, clock, who, oid, _t(60), _day(3))              # 생산 중 바뀐 것 셋
    _hotfix(client, clock, who, oid, _t(120), "fix1.png")
    _ack(client, clock, who.lead, oid, _t(135))                         # 박반장은 재전달까지 확인
    _revision(client, clock, who, oid, _t(150), "생산 중 요청")
    kinds = {e.event_type for e in db_session.query(OrderEvent).filter_by(order_id=oid)}
    assert "DRAWING_RECEIPT_CONFIRMED" in kinds and "STAGE_CHANGED" not in kinds  # 준비물 — 보통 길은 컨펌 진입을 STAGE_CHANGED 로 안 남긴다
    return oid


def test_usual_order_keeps_changes_after_complete_uncomplete_and_rework(client, clock, quiet, who):
    oid = _usual_order_with_three_changes(client, clock, who)
    _assert_seen(oid, who, history=IN_PRODUCTION, lead_alerts=[REVISION_REQUEST_LABEL])

    _complete(client, clock, who, oid, _t(180))                         # 제작 완료(생산 → 시공)
    _assert_seen(oid, who, history=IN_PRODUCTION, lead_alerts=[REVISION_REQUEST_LABEL])
    _uncomplete(client, clock, who, oid, _t(240))                       # 완료 취소(시공 → 생산)
    _assert_seen(oid, who, history=IN_PRODUCTION, lead_alerts=[REVISION_REQUEST_LABEL])
    _complete(client, clock, who, oid, _t(300))
    _rework(client, clock, who, oid, _t(360))                           # 수정 제작(시공 → 생산, 단계 이동 사건 아님)
    _assert_seen(oid, who, history=IN_PRODUCTION, lead_alerts=[REVISION_REQUEST_LABEL])
    assert _window(oid) == _t(30) and _window(oid, who.lead) == _t(135)  # 창 = 생산에 넘어온 때 · 본인이 확인한 때


def test_usual_order_home_row_still_shows_changes_after_uncomplete(client, clock, quiet, who):
    """생산 첫 화면 행(날짜 탭 '바뀜' · 받은함 · 탭 숫자가 쓰는 ``has_changes`` · ``home_alerts``)도 같은 답."""
    oid = _usual_order_with_three_changes(client, clock, who)
    _complete(client, clock, who, oid, _t(180))
    _uncomplete(client, clock, who, oid, _t(240))
    db_session.expire_all()
    rows, _stats = build_production_home(db_session, db_session.get(User, who.floor.id))
    [row] = [r for r in rows if r["id"] == oid]
    assert row["has_changes"] is True and sorted(_labels(row["home_alerts"])) == sorted(IN_PRODUCTION)


def test_later_ack_still_quiets_only_that_person(client, clock, quiet, who):
    """확인 규칙은 그대로 — 안쪽 이동 뒤에 [확인했어요]를 누르면 그 사람만 조용하고 이력은 남는다."""
    oid = _usual_order_with_three_changes(client, clock, who)
    _complete(client, clock, who, oid, _t(180))
    _ack(client, clock, who.floor, oid, _t(200))
    _uncomplete(client, clock, who, oid, _t(240))
    _check(client, clock, who, oid, _t(265), _t(150))
    _hotfix(client, clock, who, oid, _t(270), "fix2.png")                # 확인 뒤 새로 바뀐 것은 다시 알린다
    floor = _changes(oid, who.floor)
    assert _labels(floor["alerts"]) == [HOTFIX]
    assert _labels(floor["history"]) == IN_PRODUCTION + [HOTFIX]
    assert _labels(_changes(oid, who.admin)["alerts"]) == IN_PRODUCTION + [HOTFIX]


# --------------------------------------------------------------------------- #
# 대조군 — 생산에서 컨펌으로 되돌렸다가 다시 생산이면 새로 넘어온 뒤 것만(안쪽 이동 뒤에도)
# --------------------------------------------------------------------------- #
def test_back_to_confirm_and_in_again_shows_only_the_new_stay(client, clock, quiet, who):
    oid = _usual_order_with_three_changes(client, clock, who)
    _override(client, clock, who, oid, _t(180), "CONFIRM")
    _date_change(client, clock, who, oid, _t(190), _day(4))             # 다시 컨펌 기다리던 동안
    _engine(clock, oid, who.sales, "CUSTOMER_CONFIRM", "CONFIRM", "PRODUCTION", _t(200))
    _date_change(client, clock, who, oid, _t(210), _day(5))             # 새로 넘어온 뒤
    _complete(client, clock, who, oid, _t(240))
    _uncomplete(client, clock, who, oid, _t(300))
    got = _changes(oid)
    assert _labels(got["history"]) == [DATE] and got["history"][0]["at"] == _t(210)
    assert _window(oid) == _t(200)


# --------------------------------------------------------------------------- #
# 재현 2 — 넘어온 기록이 없는 옛 주문(진입 사건 없음): 확실한 흔적부터(설계서 4.1 · 여쭐 것 2 의 가)
# --------------------------------------------------------------------------- #
def _record_less_with_changes(client, clock, who, *, started: bool) -> int:
    """생산 단계로 바로 만든 옛 주문(단계 시각 00:00, 단계 이동 사건 없음). ``started`` 면 00:30 에 [제작 시작](단계는 그대로)."""
    oid = _order(who, "PRODUCTION", stage_at=T0)
    if started:
        _post(client, clock, who.admin, _t(30), f"/api/orders/{oid}/production/start", {})
        _assert_stage(oid, "PRODUCTION", T0)                            # 제작 시작은 단계 시각을 안 민다(4.1 ①의 전제)
    _date_change(client, clock, who, oid, _t(60), _day(3))
    _hotfix(client, clock, who, oid, _t(120), "fix1.png")
    _revision(client, clock, who, oid, _t(150), "생산 중 요청")
    return oid


def test_record_less_order_without_inner_moves_uses_the_stage_time(client, clock, quiet, who):
    """4.1 ① — 안쪽 이동이 없으면 단계 시각이 곧 넘어온 때(전과 같다)."""
    oid = _record_less_with_changes(client, clock, who, started=False)
    assert _labels(_changes(oid)["history"]) == IN_PRODUCTION
    assert _window(oid) == T0


def test_record_less_order_with_a_start_record_keeps_changes_after_inner_moves(client, clock, quiet, who):
    """4.1 ② — 제작 시작 기록(단계 기록 줄이 그때의 단계 시각을 적는다)으로 넘어온 때를 짚는다."""
    oid = _record_less_with_changes(client, clock, who, started=True)
    _complete(client, clock, who, oid, _t(180))
    _uncomplete(client, clock, who, oid, _t(240))
    assert _labels(_changes(oid)["history"]) == IN_PRODUCTION
    assert _window(oid) == T0


def test_record_less_order_without_any_trace_starts_at_the_first_inner_move(client, clock, quiet, who):
    """4.2 가 — 제작 시작 기록도 없으면 처음 제작 완료 때부터. 그 뒤 바뀐 것은 다음 안쪽 이동 뒤에도 남는다."""
    oid = _record_less_with_changes(client, clock, who, started=False)
    _complete(client, clock, who, oid, _t(180))
    _date_change(client, clock, who, oid, _t(210), _day(4))
    _uncomplete(client, clock, who, oid, _t(240))
    _complete(client, clock, who, oid, _t(300))
    _rework(client, clock, who, oid, _t(360))
    got = _changes(oid)
    assert _labels(got["history"]) == [DATE] and got["history"][0]["at"] == _t(210)  # 처음 완료 전 셋은 짚을 흔적이 없다(가)
    assert _window(oid) == _t(180)


# --------------------------------------------------------------------------- #
# 쿼리 — 안쪽 이동을 거친 주문 셋이어도 이벤트 한 번만 읽는다
# --------------------------------------------------------------------------- #
def test_reading_changes_after_inner_moves_stays_one_query(client, clock, quiet, who):
    oids = []
    for _ in range(3):
        oid = _record_less_with_changes(client, clock, who, started=True)
        _complete(client, clock, who, oid, _t(180))
        _uncomplete(client, clock, who, oid, _t(240))
        oids.append(oid)
    db_session.expire_all()
    loaded = [db_session.get(Order, oid) for oid in oids]
    for o in loaded:
        _ = o.structured_data, o.erp_stage_code, o.erp_stage_updated_at, o.created_at
    seen: list[str] = []
    bind = db_session.get_bind()

    def _count(_conn, _cursor, statement, *_args) -> None:
        seen.append(statement)

    event.listen(bind, "before_cursor_execute", _count)
    try:
        got = collect_production_change_alerts(db_session, loaded, None)
    finally:
        event.remove(bind, "before_cursor_execute", _count)
    assert len(seen) == 1, seen
    assert [_labels(got[oid]["history"]) for oid in oids] == [IN_PRODUCTION] * 3


# --------------------------------------------------------------------------- #
# 되짚기 차례(설계서 4.1) — 사건 줄만으로(쿼리 0)
# --------------------------------------------------------------------------- #
def _ev(kind: str, at: datetime.datetime, **payload: str) -> OrderEvent:
    return OrderEvent(order_id=1, event_type=kind, payload={k.rstrip("_"): v for k, v in payload.items()}, created_at=at)


def _old(stage: str, stage_at: datetime.datetime, history: list[dict] | None = None) -> SimpleNamespace:
    """넘어온 사건이 없는 옛 주문(ORM 대신 읽는 칸만)."""
    return SimpleNamespace(erp_stage_code=stage, erp_stage_updated_at=stage_at, created_at=T0 - datetime.timedelta(days=9),
                           structured_data={"workflow": {"stage": stage, "history": history or []}})


def _row(stage: str, at: datetime.datetime) -> dict:
    return {"stage": stage, "updated_at": at.isoformat(), "note": "단계 기록"}


def test_traces_take_the_earlier_of_the_history_row_and_the_first_inner_move():
    moved = [_ev("STAGE_OVERRIDE", _t(60), from_="생산", to="시공")]           # 강제 단계 변경 — 단계 기록 줄을 안 남긴다
    late_row = _old("CONSTRUCTION", _t(60), [_row("CONFIRM", _t(-30)), _row("CONSTRUCTION", _t(120))])
    assert compute_window_start(late_row, moved, None) == _t(60)
    early_row = _old("CONSTRUCTION", _t(60), [_row("CONFIRM", _t(-30)), _row("PRODUCTION", _t(5)), _row("CONSTRUCTION", _t(60))])
    assert compute_window_start(early_row, moved, None) == _t(5)                # 제작 시작 줄(그때의 단계 시각)이 더 이르다


def test_traces_from_an_earlier_stay_do_not_pull_the_window_back():
    """생산에서 밖으로 나갔다가 사건 없이 다시 들어온 주문 — 나가기 전 흔적(기록 줄 · 안쪽 이동)은 안 쓴다."""
    events = [_ev("PRODUCTION_COMPLETED", _t(20), from_="PRODUCTION", to="CONSTRUCTION"),
              _ev("STAGE_OVERRIDE", _t(30), from_="CONSTRUCTION", to="CONFIRM"),
              _ev("PRODUCTION_COMPLETE_REVERTED", _t(90), from_="CONSTRUCTION", to="PRODUCTION")]
    order = _old("PRODUCTION", _t(90), [_row("PRODUCTION", _t(10)), _row("CONSTRUCTION", _t(20))])
    assert compute_window_start(order, events, None) == _t(90)
    assert compute_window_start(_old("PRODUCTION", _t(80)), events[:2], None) == _t(80)  # 나간 뒤 안쪽 이동 없음 → 단계 시각(①)


def test_entry_events_still_win_and_cs_back_to_construction_is_a_new_entry():
    """넘어온 사건이 있으면 흔적은 안 본다 — 시공 → CS → 시공(밖에서 안으로)은 새로 넘어온 것이다."""
    events = [_ev("CUSTOMER_CONFIRMED", _t(10), from_="CONFIRM", to="PRODUCTION"),
              _ev("PRODUCTION_COMPLETED", _t(20), from_="PRODUCTION", to="CONSTRUCTION"),
              _ev("STAGE_CHANGED", _t(30), from_="CONSTRUCTION", to="CS"),
              _ev("STAGE_CHANGED", _t(40), from_="CS", to="CONSTRUCTION"),
              _ev("PRODUCTION_REWORK_STARTED", _t(50))]
    order = _old("PRODUCTION", _t(50), [_row("PRODUCTION", _t(1))])
    assert compute_window_start(order, events, None) == _t(40)
    assert compute_window_start(order, events[:2] + events[4:], None) == _t(10)
