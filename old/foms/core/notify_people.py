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
    """알림을 받을 사용자 번호를 모은다. 실시간으로 보낼 사람과 알림 개수를 새로 셀 사람을 여기서 정한다.

    알림을 저장할 때 받는 사람을 정하는 규칙(``foms.services.notifications.recipients``)과 같은 함수를 써서
    둘이 어긋나지 않는다. 전체 · 역할 · 팀으로 보낼 때는 협력사와 프리랜서가 빠진다.

    Args:
        target_type: ``ALL`` 은 켜진 계정 모두, ``ROLE`` 은 ``target_role`` 인 사람, ``USER`` 는 ``target_user_ids`` 의
            사람이다. 나머지는 ``target_team`` 과 ``target_manager_name`` 으로 고른다.
        include_admin: 팀이나 담당 이름으로 고를 때 관리자도 더한다.
        order_id: 담당 이름으로 고를 때, 프리랜서는 이 주문에 이어져 있어야 받는다.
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

    # 옛 팀 코드 MEASURE 인 사람도 영업팀으로 받는다.
    broad = []
    team_cond = team_condition(target_team)
    if team_cond is not None:
        broad.append(team_cond)
    if include_admin:
        broad.append(User.role == "ADMIN")
    out = broad_recipient_ids(db, or_(*broad)) if broad else set()
    # 담당 이름 칸에는 쉼표로 여러 사람이 적혀 있을 수 있다.
    out |= manager_name_recipient_ids(db, target_manager_name, order_id)
    return out
