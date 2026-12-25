"""회사 관리 화면 비교용 준비물. 사용자 한 갈래마다 한 명씩 있고, 이름이 곧 그 갈래다(모두 지어낸 이름).

번호: 관리자 1 · `people.LOGINS` 2~12 · 아래 `EXTRA` 13~21 (적힌 차례대로). 관리자는 한 명뿐이라 '마지막 관리자' 갈래를 볼 수 있다.
비밀번호 재설정 요청은 1~3 이고, 초안은 `DRAFTS` 에 적힌 차례대로 1 부터다.
실행: python -m tools.qa.fixtures.company_admin --db <파일> --egress-log <파일> [--port N]
"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from tools.qa.fixtures import people, serve

LOGINS = people.LOGINS
#: 펜 기록과 생산 화면 언어를 켜 두어야 수정 화면에 그 칸이 나온다.
ENV = {"FLASK_USE_RELOADER": "0", "STORAGE_TYPE": "local", "FOMS_PRODUCTION_PEN_RECORD": "on", "FOMS_PRODUCTION_LANG": "on"}
START = datetime(2026, 12, 10, 1, 0)

#: 아이디 → 영업팀 직원과 다른 칸. 신청 · 옛 비밀번호 방식은 `_is_…` 로 적는다.
EXTRA: dict[str, dict[str, Any]] = {
    "qa_second_factory": {"name": "시험둘공장", "team": "PRODUCTION", "production_factory": 2, "production_parts": ["cut", "edge"],
                          "production_part": "cut", "production_lead": True, "production_pen_write": True, "production_lang": "en"},
    "qa_old_off": {"name": "시험옛방식꺼짐", "is_active": False, "_is_legacy": True},
    "qa_old_on": {"name": "시험옛방식", "_is_legacy": True},
    "qa_own_menu": {"name": "시험메뉴", "team": "CS", "menu_choice": {"add": [], "remove": ["dashboard"]}, "sender_phone": "0200000000",
                    "channel_drawing_group_id": "900001"},
    "qa_assigned": {"name": "시험배정"},
    "qa_waiting": {"name": "시험신청", "team": "PRODUCTION", "_is_waiting": True},
    "qa_waiting_kept": {"name": "시험신청배정", "team": None, "_is_waiting": True},
    "qa_waiting_no": {"name": "시험신청거절", "team": "CS", "_is_waiting": True},
    "qa_leaving": {"name": "시험나갈사람", "team": None, "role": "MANAGER"},
}

#: 첫 초안에 붙여 둔 임시 파일의 자리. 초안을 버리면 이 파일을 지우도록 예약된다. 5 는 영업의 사용자 번호다.
FILE = "order-drafts/5/sent/a.jpg"
#: 초안의 열쇠 → 적은 것 · 실측방에 보낸 때(없으면 보내지 못함) · 만든 사람(`LOGINS` 의 열쇠).
DRAFTS: dict[str, tuple[dict[str, Any], str | None, str]] = {
    "sent": ({"customer_name": "시험초안하나", "phone": "010-0000-0001", "address": "서울 어딘가 2",
              "items": [{"product_name": "붙박이장", "attachments": [{"tmp_key": FILE, "filename": "a.jpg"}]}]}, "2026-12-08T03:04:05+00:00", "sales"),
    "sent-later": ({"customer_name": "시험초안둘", "phone": "010-0000-0002"}, "2026-12-09T23:30:00+00:00", "cs_manager"),
    "sent-empty": ({}, "2026-12-07T01:00:00+00:00", "sales"),
    "failed": ({"customer_name": "시험못보냄"}, None, "sales"),
    "registered": ({"customer_name": "시험등록함"}, "2026-12-06T01:00:00+00:00", "sales"),
}


def seed(ctx: Any) -> None:
    """사용자 · 재설정 요청 · 걸린 자료를 넣는다."""
    people.finish(ctx)
    extra = {username: _add_user(ctx.db_session, username, fields, number) for number, (username, fields) in enumerate(EXTRA.items())}
    _set_notification_off(extra["qa_own_menu"])
    _add_reset_requests(ctx.db_session, ctx.users["sales"].id)
    order_id = _add_order(ctx.db_session)
    for username in ("qa_assigned", "qa_waiting_kept"):
        _assign(ctx.db_session, _add_order(ctx.db_session), extra[username].id, ctx.user.id)
    _hold_marks(ctx.db_session, order_id, extra["qa_second_factory"], ctx.users["production"])
    _add_drafts(ctx.db_session, ctx.users, order_id)
    ctx.db_session.commit()


def _add_user(db: Any, username: str, fields: dict[str, Any], number: int) -> Any:
    import models
    from foms.services.security.password_policy import POLICY_VERSION_LEGACY, POLICY_VERSION_STRONG, hash_password

    values = {"role": "STAFF", "team": "SALES", "is_active": True, **fields}
    is_legacy, is_waiting = values.pop("_is_legacy", False), values.pop("_is_waiting", False)
    if is_waiting:
        values |= {"role": "VIEWER", "is_active": False, "approval_status": "PENDING"}
    user = models.User(username=username, password=hash_password("Sihum2026a"), created_at=START + timedelta(hours=number),
                       password_policy_version=POLICY_VERSION_LEGACY if is_legacy else POLICY_VERSION_STRONG, **values)
    db.add(user)
    db.flush()
    return user


def _set_notification_off(user: Any) -> None:
    from foms.services.notifications.choice_catalog import ITEMS

    user.notification_off = [ITEMS[0].key, ITEMS[-1].key]


def _add_reset_requests(db: Any, user_id: int) -> None:
    import models

    for number, (username, matched) in enumerate((("qa_sales", user_id), ("qa_nobody", None), ("QA_SALES", user_id))):
        db.add(models.PasswordResetRequest(username_submitted=username, user_id=matched, created_at=START + timedelta(hours=number)))
        db.flush()


def _add_order(db: Any) -> int:
    import models

    order = models.Order(received_date="2026-12-10", customer_name="시험손님", phone="010-0000-0000", address="서울 어딘가 1",
                         product="붙박이장", status="RECEIVED", structured_data={"workflow": {"stage": "RECEIVED"}})
    db.add(order)
    db.flush()
    return order.id


def _assign(db: Any, order_id: int, user_id: int, admin_id: int) -> None:
    import models

    db.add(models.OrderAssignment(order_id=order_id, user_id=user_id, domain="SALES", source="SELF_CLAIM", assigned_by_user_id=admin_id))


def _hold_marks(db: Any, order_id: int, first: Any, second: Any) -> None:
    """두 사람이 함께 작업하고 있는 장 둘."""
    import models
    from foms.services.production import mark_crew

    crew = mark_crew.join(mark_crew.join([], first.id, first.name, START), second.id, second.name, START)
    for number in range(2):
        db.add(models.ProductionPartMark(order_id=order_id, drawing_key=f"sheet-{number}", part="edge", holders=crew,
                                         **mark_crew.summarize(crew)))


def _add_drafts(db: Any, users: dict[str, Any], order_id: int) -> None:
    """새 주문 마법사의 초안. `registered` 만 이미 주문이 되었다."""
    import models

    for number, (key, (typed, sent_at, author)) in enumerate(DRAFTS.items()):
        send = {"pushed": bool(sent_at), "sent_at": sent_at, "message_id": f"m{number}", "group_id": "900001"}
        saved_at = START + timedelta(hours=number)
        db.add(models.OrderDraft(
            user_id=users[author].id, order_id=order_id if key == "registered" else None, draft_key=key, step=4,
            payload={"schema_version": 1, "step": 4, "data": typed}, send_history={"channeltalk_push_measure_room": send},
            created_at=saved_at, updated_at=saved_at, expires_at=datetime(2027, 1, 1)))
        db.flush()


if __name__ == "__main__":
    serve(seed, logins=LOGINS)
