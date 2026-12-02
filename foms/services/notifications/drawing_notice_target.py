"""도면 알림의 영업 쪽 받는 사람 규칙 — 도면 전달 · 전달 취소 · AS 도면 전달 · 도면 마감 알림이 같이 쓴다.

``foms/api/drawing/erp_orders_drawing.py`` 의 ``_drawing_notice_target`` 을 이름만 바꿔 옮겼다(설계서
``docs/specs/2026-11-22-production-drawing-arrival-upgrade_SPEC.md`` §9-3). 백그라운드 도면 마감 알림이 api 층을
거꾸로 부르지 않게 서비스 층에 둔다. 부르는 곳 넷은 ``tests/domains/test_drawing_notice_target_relocation.py`` 가 고정한다.
"""

from __future__ import annotations

from typing import Any, Optional, Set, Tuple

from sqlalchemy import func

from foms.services.notifications.recipients import (
    broad_recipient_ids,
    linked_freelancers,
    manager_name_recipient_ids,
    matching_manager_names,
    receiving_manager_names,
    team_condition,
)
from foms.services.orders.manager_names import MANAGER_NAMES_SEPARATOR, normalize_name_list
from foms.services.sales_commission.links import REL_CREATOR, REL_ORDERER
from models import User

#: 담당자 이름에 이 글자가 들어간 주문(양산지사·양산)은 관리자가 직접 처리한다 — 담당자 경로에
#: 더해 관리자 역할 전원에게도 알림을 보낸다(2026-09-30 사용자 확정, 이시영).
ADMIN_HANDLED_MANAGER_KEYWORD = '양산'
#: 위 주문의 알림에 합집합으로 붙이는 역할(``Notification.target_role``).
ADMIN_HANDLED_TARGET_ROLE = 'ADMIN'
#: 담당 칸에 이름이 없어도 도면 알림을 받는 연결 관계 — 발주사(개인영업, 사장님 답 181) · 직접 등록(답 186).
#: 담당 관계는 담당 칸 이름 맞추기가 이미 본다.
LINKED_RELATIONS = (REL_ORDERER, REL_CREATOR)
#: 이 관계로 걸린 켜진 프리랜서가 받으면 그 주문은 개인영업 — 영업팀 전체로 되돌리지 않는다(답 184 "그 개인한테만").
#: 개인영업 판정 정본은 수수료 계산(``sales_commission.calc.resolve_owner`` — 발주사 칸 = 켜진 프리랜서 맞출 이름)이고,
#: 저장 훅이 같은 규칙으로 이 연결 줄을 만든다(``sales_commission.links.desired_links``).
PERSONAL_SALES_RELATION = REL_ORDERER

#: ``(target_team, target_manager_name, target_role)``
NoticeTarget = Tuple[Optional[str], Optional[str], Optional[str]]


def drawing_notice_target(db: Any, manager_name: Any, *, partner: bool = False,
                          order_id: Any = None) -> NoticeTarget:
    """도면 알림의 영업 쪽 수신 대상 ``(target_team, target_manager_name, target_role)``.

    외부 협력사 주문(``partner``) → CS 팀. 담당이 협력사 직원이라 알림을 받지 않으므로 우리 쪽은
    CS 가 챙긴다(스펙 §16 — 이름으로 찾으면 같은 이름의 우리 직원에게 가거나 영업팀 전체로 퍼진다).
    라홈·하우드 → CS 팀(TEAMS 의 CS = 라홈팀/하우드팀). 그 밖은 **담당 영업 본인만** 받는다 — 팀과 이름을
    함께 넣으면 수신자 resolver 가 합집합을 만들어 영업팀 전원에게 퍼진다. 담당 이름은 그 주문 알림을 실제로 받는 사람이
    있을 때만 남긴다(``recipients.receiving_manager_names`` — 받는 사람 펼치기와 한 벌 규칙, J8). 이름만 같은 남의 주문
    프리랜서처럼 맞아도 받을 사람이 없으면 안 맞는 이름과 같다(사장님 답 203). 주문 번호 없이 부르면 예전처럼 계정 이름 ·
    맞출 이름과 맞는지만 본다(``matching_manager_names``). 남은 이름이 없으면 알림이 사라지지 않게 영업팀 전체로 되돌린다.

    담당 칸에 이름이 없어도 그 주문에 연결 줄로 걸린 켜진 프리랜서는 받는다 — 발주사 칸(개인영업, 2026-12-02 사장님 답 181) ·
    직접 등록(답 186). ``order_id`` 주문의 :data:`LINKED_RELATIONS` 줄로 그 사람의 맞출 이름을 담당 이름 뒤에 더한다
    (``recipients.linked_freelancers``). 담당 칸이 아무에게도 안 맞을 때: 개인영업(:data:`PERSONAL_SALES_RELATION` 줄로 걸린 켜진
    프리랜서가 있음)이면 그 사람만 받고(답 184 "그 개인한테만"), 직접 등록만 있으면 영업팀 전체에 그 사람을 더한다(답 184 는
    개인영업만 물었다). 라홈 · 하우드 · 협력사 주문은 지금처럼 CS 만 받는다.

    담당자 이름에 :data:`ADMIN_HANDLED_MANAGER_KEYWORD`('양산')가 들어가면 관리자가 처리하는
    건이라 ``target_role='ADMIN'`` 을 함께 넣는다(담당 계정도 계속 받는 합집합). 이 경우엔
    관리자가 이미 받으므로 이름이 안 맞아도 영업팀 전체로 되돌리지 않는다.

    Args:
        db: 세션(이름 맞추기 쿼리 1개 + 켜진 프리랜서가 이름 후보이고 주문 번호를 주면 받는지 보는 연결 줄 쿼리 1개 +
            켜진 프리랜서가 있고 주문 번호를 주면 발주사 · 직접 등록 연결 줄 쿼리 1개 — 맞출 이름 표는 요청 · 트랜잭션 캐시).
        manager_name: 주문 담당 표시 글(``order_manager_label`` — 여러 명이면 ``", "`` 로 이은 값).
        partner: 외부 협력사 주문이면 True.
        order_id: 알림이 가리키는 주문 번호(없으면 연결 줄 프리랜서를 더하지 않는다 — 예전 답 그대로).

    Returns:
        ``(target_team, target_manager_name, target_role)`` — 알림 줄 칸에 그대로 넣는다.
    """
    if partner:
        return 'CS', None, None
    name = (manager_name or '').strip()
    if '라홈' in name or '하우드' in name:
        return 'CS', None, None
    admin_handled = ADMIN_HANDLED_MANAGER_KEYWORD in name
    role = ADMIN_HANDLED_TARGET_ROLE if admin_handled else None
    # MULTI-MGR-01: 담당자 여러 명이면 맞는 사람 모두가 받는다
    # (target_manager_name 에 ", " 로 이어 넣고, 수신자 resolver 가 나눠 읽는다).
    names = normalize_name_list(name)
    matched_names = (receiving_manager_names(db, names, order_id) if order_id is not None
                     else matching_manager_names(db, names))
    linked = linked_freelancers(db, order_id, LINKED_RELATIONS, already=matched_names)
    joined = MANAGER_NAMES_SEPARATOR.join(matched_names + [person.name for person in linked]) or None
    personal = any(PERSONAL_SALES_RELATION in person.relations for person in linked)
    if matched_names or admin_handled or personal:
        return None, joined, role
    return 'SALES', joined, None


def notice_target_user_ids(db: Any, target: NoticeTarget, order_id: Any) -> Set[int]:
    """:func:`drawing_notice_target` 결과를 사람 id 로 — 알림 state 를 만드는 규칙과 같은 길로 센다.

    팀 · 역할 = 넓은 경로(켜진 우리 직원, 협력사 · 켜진 프리랜서 뺌), 이름 = 담당 이름 경로(켜진 프리랜서는 그 주문에
    연결 줄이 있을 때만). ``recipients.resolve_recipients_for_notification`` 과 같은 두 정본 함수만 쓴다.

    Args:
        db: 세션.
        target: ``(target_team, target_manager_name, target_role)``.
        order_id: 알림이 가리키는 주문 번호(프리랜서 연결 판정).

    Returns:
        user id 집합.
    """
    team, names, role = target
    out: Set[int] = set()
    team_cond = team_condition(team)
    if team_cond is not None:
        out |= broad_recipient_ids(db, team_cond)
    if role:
        out |= broad_recipient_ids(db, func.upper(User.role) == str(role).strip().upper())
    if names:
        out |= manager_name_recipient_ids(db, names, order_id)
    return out


__all__ = [
    "ADMIN_HANDLED_MANAGER_KEYWORD",
    "ADMIN_HANDLED_TARGET_ROLE",
    "LINKED_RELATIONS",
    "NoticeTarget",
    "PERSONAL_SALES_RELATION",
    "drawing_notice_target",
    "notice_target_user_ids",
]
