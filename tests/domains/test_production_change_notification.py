"""생산 담당 팀 벨 알림 서비스·훅 계약 (B1).

- 게이트: 비생산 단계·비ERP → 무알림.
- 생성 + fan_out: 생산 단계 → PRODUCTION_ORDER_CHANGED. 받는 사람은 종류마다 다르다(2026-12-17 사장님 답) —
  도면 종류는 생산팀 row 1개, 시공일 · 품목 취소 · 주문 취소는 생산팀 + 그 주문 담당 영업 row 2개
  (자세한 규칙 시험은 ``test_notification_facts_and_targets_1217.py``).
- 무음 회귀 차단: 활성 사용자가 0명인 팀을 대상으로 삼으면 fan_out 이 0건이 되어 알림이
  아무에게도 안 간다(원래 PRODUCTION 팀이 그 상태였다). 팀 선택과 push 유형 등록을
  테스트로 고정한다.
- debounce: 같은 order+type+팀 60초 내 → 기존 row 갱신(신규 없음, actor 무관).
- 취소 알림: kind='cancelled'.
- 훅 4곳(구조화 PUT 헬퍼·field_update·도면 전달·휴지통 삭제) 각 종류의 받는 곳 수만큼.
"""

from __future__ import annotations

from db import db_session
from foms.services.notifications.production_change import (
    NOTIFICATION_TYPE,
    TARGET_TEAMS,
    apply_production_change_alert,
    finalize_production_change_alert,
)
from models import Notification, NotificationUserState, Order
from tests.support import production_words_home as home_words
from tests.support.production_open_home import HOME
from tests.support.users import make_user as _make_user
from tests.support.session_login import login_user as _login



def _make_order(
    *, stage: str = "생산", status: str | None = None, sd: dict | None = None, is_erp: bool = True
) -> Order:
    order = Order(
        received_date="2026-07-01",
        customer_name="알림 고객",
        phone="010-0000-0000",
        address="Seoul",
        product="붙박이장",
        status=status or ("PRODUCTION" if stage in ("생산", "PRODUCTION") else "RECEIVED"),
        manager_name="담당",
        is_erp_order=is_erp,
        structured_data=sd if sd is not None else {"workflow": {"stage": stage}, "parties": {"customer": {"name": "홍길동"}}},
        erp_stage_code=stage,
    )
    db_session.add(order)
    db_session.commit()
    return order


def _notifs(order_id: int) -> list[Notification]:
    return (
        db_session.query(Notification)
        .filter(Notification.order_id == order_id, Notification.notification_type == NOTIFICATION_TYPE)
        .all()
    )


# --- 수신 팀 선택 (무음 회귀 차단) ------------------------------------------


def test_target_teams_are_teams_that_actually_have_users():
    """수신 팀은 생산 첫 화면을 보는 팀이고(알림이 그 화면을 연다), **실사용자가 있는** CS·영업이 늘 들어 있어야 한다.

    운영 DB 실측(2026-08-05·2026-10-27): PRODUCTION·SHIPMENT 팀은 활성 사용자 0명이다. 그
    팀만 target 으로 두면 fan_out 이 0건 = 무음 알림이 된다(ADMIN 은 팬아웃 대상이 아니다).
    2026-10-27 사용자 결정 — 생산 단계 도면 수정은 생산팀 전원이 알아야 하고 생산팀 계정은
    전원 만든다 — 으로 PRODUCTION 을 넣는다. CS·영업이 함께 받으므로 무음이 아니다.
    2026-11-21: 생산 **쓰기**는 관리자 · 생산팀만(PRODUCTION_EDIT)이지만 CS · 영업은 보기로 계속 받는다
    (설계서 2026-11-21-production-pc-viewer §13 결정 2) — 그래서 비교 대상이 쓰기 정책이 아니라 보기 팀이다.
    """
    from foms.services.production.home_access import PRODUCTION_HOME_TEAMS

    assert set(TARGET_TEAMS) <= set(PRODUCTION_HOME_TEAMS), "생산 화면을 못 보는 팀에 알림을 보내고 있다"
    assert {"CS", "SALES"} <= set(TARGET_TEAMS), "실사용자가 있는 팀이 빠지면 무음 알림이 된다"
    assert "PRODUCTION" in TARGET_TEAMS, "생산 단계 도면 수정은 생산팀 전원이 알아야 한다(2026-10-27)"
    assert "SHIPMENT" not in TARGET_TEAMS, "활성 사용자 0명인 팀 = 무음 알림"


def test_push_type_is_registered():
    """``_DEFAULT_P1_TYPES`` 미등재면 enqueue 해도 조용히 no-op 된다(푸시 무음)."""
    from types import SimpleNamespace

    from foms.services.notifications.link_target import open_target
    from foms.services.notifications.push_sender import _DEFAULT_P1_TYPES

    assert NOTIFICATION_TYPE in _DEFAULT_P1_TYPES

    # DB 없이 순수 객체로 판정한다(세션을 건드리면 실패가 다음 테스트로 번진다).
    notif = Notification(
        order_id=1, notification_type=NOTIFICATION_TYPE, target_type="TEAM",
        target_team=TARGET_TEAMS[0], title="t", message="m",
    )
    # 딥링크는 주문 상세가 아니라 생산 첫 화면 '바뀐 것' 탭이어야 한다(이 알림의 작업 화면, 2026-11-21 §9-6).
    # 생산팀이 열면 생산 첫 화면 '바뀐 것' 탭의 그 주문(설계서 2026-12-17 §4-2).
    assert open_target(notif, None, SimpleNamespace(team="PRODUCTION", role="STAFF", partner_org_id=None), phone=True).url.startswith(f"{HOME}?tab=changes")


# --- 게이트 ----------------------------------------------------------------


def test_gate_blocks_non_production_stage(app):
    order = _make_order(stage="MEASURE", status="MEASURE")
    notifs, created = apply_production_change_alert(
        db_session, order, "construction_date", "7/20 → 7/28",
        actor_user_id=None, actor_name="tester",
    )
    assert notifs == [] and created is False
    assert _notifs(order.id) == []


def test_gate_blocks_non_erp(app):
    order = _make_order(stage="생산", is_erp=False)
    notifs, created = apply_production_change_alert(
        db_session, order, "construction_date", "x",
        actor_user_id=None, actor_name="tester",
    )
    assert notifs == [] and created is False


# --- 생성 + fan_out --------------------------------------------------------


def test_creates_one_notification_per_team_and_fans_out(app):
    members = {
        team: _make_user(f"prod_bell_{team.lower()}", role="STAFF", team=team)
        for team in TARGET_TEAMS
    }
    cs_member = members.pop("CS")  # 시공일 변경은 생산팀 + 담당 영업만 받는다 — CS 는 대조군(2026-12-17)
    order = _make_order(stage="생산")
    notifs, created = apply_production_change_alert(
        db_session, order, "construction_date", "7/20 → 7/28",
        actor_user_id=None, actor_name="실측담당",
    )
    assert created is True
    assert len(notifs) == 2
    assert {n.target_team for n in notifs} == {"PRODUCTION", "SALES"}
    for notif in notifs:
        assert notif.notification_type == NOTIFICATION_TYPE
        assert "시공일 변경" in notif.title
        assert "7/20 → 7/28" in notif.message
        # 그 팀 유저에게만 state 생성(fan_out) — 한 사용자는 팀 하나라 벨엔 1건.
        state_user_ids = {
            uid
            for (uid,) in db_session.query(NotificationUserState.user_id).filter(
                NotificationUserState.notification_id == notif.id
            )
        }
        assert state_user_ids == {members[notif.target_team].id}
        assert cs_member.id not in state_user_ids


def test_fan_out_reaches_every_target_team_member(app):
    """무음 회귀의 최종 판정 — 알림 1회로 전 대상 팀 사용자가 state 를 갖는다."""
    users = [
        _make_user(f"prod_fan_{team.lower()}", role="STAFF", team=team) for team in ("PRODUCTION", "SALES")
    ]
    cs_user = _make_user("prod_fan_cs", role="STAFF", team="CS")
    order = _make_order(stage="생산")
    notifs, _ = apply_production_change_alert(
        db_session, order, "construction_date", "7/20 → 7/28",
        actor_user_id=None, actor_name="실측담당",
    )
    reached = {
        uid
        for (uid,) in db_session.query(NotificationUserState.user_id).filter(
            NotificationUserState.notification_id.in_([n.id for n in notifs])
        )
    }
    assert reached == {u.id for u in users} and cs_user.id not in reached


# --- debounce --------------------------------------------------------------


def test_debounce_updates_existing_within_60s(app):
    for team in TARGET_TEAMS:
        _make_user(f"prod_bell2_{team.lower()}", role="STAFF", team=team)
    order = _make_order(stage="생산")
    first, c1 = apply_production_change_alert(
        db_session, order, "construction_date", "7/20 → 7/28",
        actor_user_id=1, actor_name="A",
    )
    db_session.commit()
    # 다른 actor 여도 같은 order+type+팀 이면 병합(생산 알림은 팀 공지 성격).
    second, c2 = apply_production_change_alert(
        db_session, order, "construction_date", "7/28 → 8/2",
        actor_user_id=2, actor_name="B",
    )
    assert c1 is True and c2 is False
    assert [n.id for n in first] == [n.id for n in second]
    # 팀당 정확히 1개 — 팀을 debounce 조건에서 빼면 여기가 늘어난다.
    assert len(_notifs(order.id)) == 2  # 생산팀 + 담당 영업 — 받는 곳마다 정확히 1개
    assert all("8/2" in n.message for n in second)


def test_debounce_does_not_merge_different_kind(app):
    """'도면 바뀜' 직후 다른 종류가 와도 앞 줄을 덮지 않고 새 줄(=폰 알림)이 생긴다."""
    for team in TARGET_TEAMS:
        _make_user(f"prod_bell4_{team.lower()}", role="STAFF", team=team)
    order = _make_order(stage="생산")
    first, c1 = apply_production_change_alert(
        db_session, order, "drawing_hotfix", "도면팀 A 님이 고쳐",
        actor_user_id=1, actor_name="A", merge=False,
    )
    db_session.commit()
    second, c2 = apply_production_change_alert(
        db_session, order, "construction_date", "7/20 → 7/28",
        actor_user_id=2, actor_name="B",
    )
    db_session.commit()
    assert c1 is True and c2 is True
    assert {n.id for n in first}.isdisjoint({n.id for n in second})
    assert len(first) == 1 and len(second) == 2  # 도면 종류는 생산팀만, 시공일은 생산팀 + 담당 영업
    assert len(_notifs(order.id)) == 3
    for n in first:
        db_session.refresh(n)
        assert "도면 바뀜" in n.title and "고쳐" in n.message
    assert all("시공일 변경" in n.title for n in second)


def test_debounce_merges_only_into_latest_same_kind(app):
    """같은 종류라도 사이에 다른 종류가 끼면 옛 줄로 거슬러 합치지 않는다(최신 변경이 맨 위)."""
    for team in TARGET_TEAMS:
        _make_user(f"prod_bell5_{team.lower()}", role="STAFF", team=team)
    order = _make_order(stage="생산")
    first, _ = apply_production_change_alert(
        db_session, order, "construction_date", "7/20 → 7/28",
        actor_user_id=1, actor_name="A",
    )
    db_session.commit()
    apply_production_change_alert(
        db_session, order, "drawing", "도면 재전달",
        actor_user_id=1, actor_name="A",
    )
    db_session.commit()
    third, c3 = apply_production_change_alert(
        db_session, order, "construction_date", "7/28 → 8/2",
        actor_user_id=1, actor_name="A",
    )
    db_session.commit()
    assert c3 is True
    # 생산팀 줄은 사이에 도면이 끼었으니 옛 줄로 거슬러 합치지 않고 새 줄을 만든다.
    # 영업 줄은 도면 종류를 받지 않아 사이에 낀 것이 없으니 그대로 합친다(2026-12-17).
    prod_first = [n for n in first if n.target_team == "PRODUCTION"]
    assert {n.id for n in prod_first}.isdisjoint({n.id for n in third})
    assert len(_notifs(order.id)) == 2 + 1 + 1  # 시공일(2) + 도면(생산팀 1) + 시공일(생산팀 새 줄 1, 영업은 합침)
    for n in prod_first:
        db_session.refresh(n)
        assert "7/28)" in n.message and "8/2" not in n.message


def test_cancelled_kind_alert(app):
    order = _make_order(stage="생산", status="DELETED")
    notifs, created = apply_production_change_alert(
        db_session, order, "cancelled", "",
        actor_user_id=None, actor_name="admin",
    )
    assert created is True
    assert all(home_words.ORDER_CANCELLED in n.title for n in notifs)


def test_finalize_is_safe(app):
    for team in TARGET_TEAMS:
        _make_user(f"prod_bell3_{team.lower()}", role="STAFF", team=team)
    order = _make_order(stage="생산")
    with app.test_request_context():
        notifs, created = apply_production_change_alert(
            db_session, order, "drawing", "도면 재전달",
            actor_user_id=None, actor_name="도면팀",
        )
        db_session.commit()
        # push/realtime 미구성 환경에서도 예외 없이 통과해야 한다.
        finalize_production_change_alert(db_session, notifs, created_new=created)
        # 빈 리스트·None·구 계약(단일 객체) 전부 무예외.
        finalize_production_change_alert(db_session, [], created_new=False)
        finalize_production_change_alert(db_session, None, created_new=False)
        finalize_production_change_alert(db_session, notifs[0], created_new=False)


def test_admins_in_target_teams_get_no_state_or_realtime(app, monkeypatch):
    """관리자는 생산 · 영업팀 소속이어도 생산 변경 알림을 받지 않는다(사장님 2026-12-14 "둘 다 끄기").

    같은 팀의 일반 직원은 그대로 받는다(대조군). 종 숫자 실시간도 받는 사람 줄과 같아야 한다.
    시공일 변경의 받는 곳은 생산팀 + 담당 영업이라 CS 직원은 대조군으로 안 받는다(2026-12-17).
    """
    from foms.services.notifications import realtime_notifications as rt

    admins = {_make_user(f"chg_adm_{t.lower()}", role="ADMIN", team=t).id for t in TARGET_TEAMS}
    staff = {_make_user(f"chg_stf_{t.lower()}", role="STAFF", team=t).id for t in ("PRODUCTION", "SALES")}
    cs_staff = _make_user("chg_stf_cs", role="STAFF", team="CS").id
    emitted: list[set[int]] = []
    monkeypatch.setattr(rt, "emit_erp_notification_to_users", lambda ids, *a, **k: emitted.append(set(ids)))
    order = _make_order(stage="생산")
    with app.test_request_context():
        notifs, created = apply_production_change_alert(
            db_session, order, "construction_date", "7/20 → 7/28", actor_user_id=None, actor_name="실측담당",
        )
        db_session.commit()
        finalize_production_change_alert(db_session, notifs, created_new=created)
    got = {s.user_id for s in db_session.query(NotificationUserState).filter(
        NotificationUserState.notification_id.in_([n.id for n in notifs]))}
    assert staff <= got and not (got & admins) and cs_staff not in got
    assert emitted and not any(ids & admins for ids in emitted)


# --- 훅 4곳 ----------------------------------------------------------------


def test_hook_structured_helper_emits(app):
    from foms.api.erp_orders_structured import _emit_production_change_if_needed

    for team in ("PRODUCTION", "SALES"):
        _make_user(f"hook_st_{team.lower()}", role="STAFF", team=team)
    order = _make_order(stage="생산")
    old_sd = {"schedule": {"construction": {"date": "2026-07-20"}}}
    new_sd = {"schedule": {"construction": {"date": "2026-07-28"}}}
    with app.test_request_context():
        notifs, created = _emit_production_change_if_needed(db_session, order, old_sd, new_sd)
    assert created is True
    assert len(notifs) == 2
    assert all(n.notification_type == NOTIFICATION_TYPE for n in notifs)
    assert all("7/20 → 7/28" in n.message for n in notifs)


def test_hook_field_update_scheduled_date(client):
    user = _make_user("fu_bell", role="ADMIN")
    for team in ("PRODUCTION", "SALES"):
        _make_user(f"fu_st_{team.lower()}", role="STAFF", team=team)
    _login(client, user)
    order_id = _make_order(
        stage="생산",
        sd={"workflow": {"stage": "생산"}, "schedule": {"construction": {"date": "2026-07-20"}}, "parties": {"customer": {"name": "홍"}}},
    ).id

    resp = client.post(
        "/api/update_order_field",
        json={"order_id": order_id, "field": "scheduled_date", "value": "2026-07-28"},
    )
    assert resp.status_code == 200
    assert len(_notifs(order_id)) == 2


def test_hook_drawing_transfer(app):
    from foms.api.drawing.erp_orders_drawing import perform_drawing_transfer

    user = _make_user("tr_bell", role="ADMIN")
    _make_user("tr_st_production", role="STAFF", team="PRODUCTION")
    order = _make_order(
        stage="생산",
        sd={
            "workflow": {"stage": "생산"},
            "parties": {"customer": {"name": "홍"}, "manager": {"name": "영업 김"}},
            "assignments": {"drawing_assignee_user_ids": [user.id]},
        },
    )
    with app.test_request_context():
        payload, status = perform_drawing_transfer(
            db_session, order, order.id, user, user.id,
            note="재전달",
            # 도면 key 경로여야 materialize_transfer_attachments 를 통과한다(leak 필터).
            # 통과하지 못하면 전달 파일 0장이 되어 빈 전달 가드에 400 으로 막힌다.
            files=[{"key": f"orders/{order.id}/drawing_wizard/exports/d1.png",
                    "filename": "d1.png", "replace_of": "NEW"}],  # 2026-11-25 D2: 생산 단계 파일은 바꿀 도면을 고른다
        )
    assert payload.get("success") is True
    assert [n.target_team for n in _notifs(order.id)] == ["PRODUCTION"]  # 도면 종류는 생산팀만(2026-12-17)


def test_hook_trash_delete_order(client):
    user = _make_user("trash_bell", role="ADMIN")
    for team in ("PRODUCTION", "SALES"):
        _make_user(f"trash_st_{team.lower()}", role="STAFF", team=team)
    _login(client, user)
    order_id = _make_order(stage="생산").id

    resp = client.post(f"/delete/{order_id}", follow_redirects=False)
    assert resp.status_code in (302, 303)
    notifs = _notifs(order_id)
    assert len(notifs) == 2
    assert all("주문 취소" in n.title for n in notifs)


# --- 품목 취소(F-13, 2026-11-09) ----------------------------------------------


def test_item_cancel_kind_has_label_and_never_merges(app):
    """품목 취소는 라벨 '품목 취소'로, merge=False 라 1분 안에 두 번 와도 팀마다 row 가 둘(첫 품목 이름이 안 사라진다)."""
    from foms.services.notifications.production_change import _KIND_LABEL

    assert _KIND_LABEL["item_cancel"] == "품목 취소"
    actor = _make_user("item_cancel_actor", team="CS")
    for team in ("PRODUCTION", "SALES"):
        _make_user(f"item_st_{team.lower()}", role="STAFF", team=team)
    order = _make_order()
    first, created1 = apply_production_change_alert(
        db_session, order, "item_cancel", "거실장 취소 · 고객 요청", actor_user_id=actor.id, actor_name=actor.name, merge=False,
    )
    second, created2 = apply_production_change_alert(
        db_session, order, "item_cancel", "몰딩 벽박이장 취소", actor_user_id=actor.id, actor_name=actor.name, merge=False,
    )
    db_session.commit()
    assert created1 and created2
    rows = _notifs(order.id)
    assert len(rows) == 2 * 2  # 생산팀 + 담당 영업, 두 번
    messages = {r.message for r in rows}
    assert any("품목 취소 (거실장 취소 · 고객 요청)" in m for m in messages)
    assert any("품목 취소 (몰딩 벽박이장 취소)" in m for m in messages)


def test_two_day_install_change_does_not_read_as_same_day_twice(app):
    """이틀 시공 날짜를 바꿔도 잠금 화면이 '7/20 → 7/20'(같은 날 두 번)이 되지 않는다 — 실제 저장 길(12-18 판정)."""
    from foms.api.erp_orders_structured import _emit_production_change_if_needed
    from foms.services.notifications.push_text import resolve

    for team in ("PRODUCTION", "SALES"):
        _make_user(f"two_day_{team.lower()}", role="STAFF", team=team)
    cases = [  # (옛 날짜, 새 날짜, 사실 칸 날짜, 잠금 화면 본문, 종 글)
        ("2026-07-20", "2026-07-20, 2026-07-21", {"date": "2026-07-21"}, "7/21 시공일이 추가됐습니다",
         "7/20 → 7/20, 7/21"),
        ("2026-07-20, 2026-07-21", "2026-07-20", {"date_from": "2026-07-21", "date": "2026-07-20"},
         "7/21 시공일이 빠졌습니다", "7/20, 7/21 → 7/20"),
        ("2026-07-20, 2026-07-21", "2026-07-20, 2026-07-24", {"date_from": "2026-07-21", "date_to": "2026-07-24"},
         "7/21 → 7/24", "7/20, 7/21 → 7/20, 7/24"),
        ("2026-07-20", "2026-07-28", {"date_from": "2026-07-20", "date_to": "2026-07-28"}, "7/20 → 7/28",
         "7/20 → 7/28"),
    ]
    for old, new, dates, body, bell in cases:
        order = _make_order(stage="생산")
        old_sd = {"schedule": {"construction": {"date": old}}}
        new_sd = {"schedule": {"construction": {"date": new}}}
        with app.test_request_context():
            notifs, _created = _emit_production_change_if_needed(db_session, order, old_sd, new_sd)
        assert notifs
        for notif in notifs:
            assert notif.facts == {"kind": "construction_date", **dates}
            assert bell in notif.message
            assert resolve(notif.notification_type, notif.title, notif.facts) == ("시공일 변경", body)


def test_field_update_adding_a_day_does_not_read_as_same_day_twice(client):
    """대시보드 시공일 칸에서 7/20 을 '7/20, 7/21' 로 늘려도 사실 칸은 늘어난 7/21 만 적는다."""
    user = _make_user("fu_two_day", role="ADMIN")
    for team in ("PRODUCTION", "SALES"):
        _make_user(f"fu_two_day_{team.lower()}", role="STAFF", team=team)
    _login(client, user)
    order_id = _make_order(
        stage="생산",
        sd={"workflow": {"stage": "생산"}, "schedule": {"construction": {"date": "2026-07-20"}}, "parties": {"customer": {"name": "홍"}}},
    ).id
    resp = client.post(
        "/api/update_order_field",
        json={"order_id": order_id, "field": "scheduled_date", "value": "2026-07-20, 2026-07-21"},
    )
    assert resp.status_code == 200
    notifs = _notifs(order_id)
    assert notifs
    assert all(n.facts == {"kind": "construction_date", "date": "2026-07-21"} for n in notifs)
