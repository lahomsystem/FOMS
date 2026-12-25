"""알림을 받을 사람을 고른다."""

from sqlalchemy import func, or_

from foms.core.old_place import look_up_each_time
from foms.services.notifications import recipients
from models import User

broad_recipient_ids = look_up_each_time(recipients, recipients.broad_recipient_ids)
manager_name_recipient_ids = look_up_each_time(recipients, recipients.manager_name_recipient_ids)
team_condition = look_up_each_time(recipients, recipients.team_condition)


def resolve_notification_recipient_user_ids(
    db, target_type=None, target_team=None, target_manager_name=None,
    target_user_ids=None, include_admin=True, target_role=None, order_id=None
):
    """알림 타겟 기준으로 수신 사용자 ID 집합을 계산(실시간 소켓 전송 · 배지 무효화 대상).

    target_type:
      ALL  -> 전체 활성 사용자
      ROLE -> target_role 역할의 활성 사용자 (NOTIF-ROLE-01)
      TEAM -> target_team 기준
      USER -> target_user_ids 직접 지정
      ORDER/None -> 기존 방식 (target_team/target_manager_name)

    `resolve_recipients_for_notification`(state 물질화)과 같은 공통 규칙(``recipients.broad_recipient_ids`` ·
    ``recipients.manager_name_recipient_ids``)만 쓴다 — 넓은 경로는 협력사 · 켜진 프리랜서를 빼고, 담당 이름
    경로의 프리랜서는 ``order_id`` 주문에 연결 줄이 있어야 받는다(FCOMM-01 겹 5 · 검수 A4). 그래야 소켓 전송 ·
    배지 무효화 대상이 실제 state 수신자와 어긋나지 않는다. ``include_admin`` 은 관리자(ADMIN)를 더한다.
    """
    ttype = (target_type or "").strip().upper()

    if ttype == "ALL":
        return broad_recipient_ids(db)

    role = (target_role or "").strip().upper()
    if ttype == "ROLE" and role:
        return broad_recipient_ids(db, func.upper(User.role) == role)

    if ttype == "USER" and target_user_ids:
        out = set()
        for uid in target_user_ids:
            try:
                out.add(int(uid))
            except (TypeError, ValueError):
                continue
        return out

    # MEASURE 표기 계정도 영업(SALES)으로 받는다 — recipients 팀 경로와 같은 집합(배지 무효화 일치).
    broad = []
    team_cond = team_condition(target_team)
    if team_cond is not None:
        broad.append(team_cond)
    if include_admin:
        broad.append(User.role == "ADMIN")
    out = broad_recipient_ids(db, or_(*broad)) if broad else set()
    # MULTI-MGR-01: "김의종, 한용희" = 담당자 여러 명(recipients 와 같은 규칙).
    out |= manager_name_recipient_ids(db, target_manager_name, order_id)
    return out
