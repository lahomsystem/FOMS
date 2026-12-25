"""알림 한 줄을 누가 받을지 정하고 사람마다 받는 줄을 만든다."""

from typing import Any, Dict, FrozenSet, List, NamedTuple, Optional, Sequence, Set, Tuple

from sqlalchemy import func

from foms.areas.notify.queries.recipients import (
    _int_or_none,
    _linked_rows,
    _recipients_by_name,
    broad_recipient_ids,
    ensure_user_states,
    team_condition,
)
from foms.services.orders.manager_names import normalize_name_list
from foms.services.sales_commission.links import cached_snapshot
from foms.services.sales_commission.names import normalize_name
from models import NotificationEvent, NotificationEventType, NotificationRecipientSource, NotificationUserState, User

# 우선순위: 더 구체적인 경로가 낮은 우선순위를 덮어쓴다.
_SOURCE_ORDER = (
    NotificationRecipientSource.TARGET_ALL,
    NotificationRecipientSource.TARGET_ROLE,
    NotificationRecipientSource.TARGET_TEAM,
    NotificationRecipientSource.TARGET_MANAGER_NAME,
    NotificationRecipientSource.TARGET_USER,
)


def manager_name_recipient_ids(db, target_manager_name: Any, order_id: Any = None) -> Set[int]:
    """담당 이름 경로 받는 사람.

    이름이 같은 켜진 우리 직원(협력사 아님)이 받는다. 켜진 프리랜서는 이름(계정 이름 또는 설정의 맞출 이름)이
    대상 이름에 있고 **그 주문에 연결 줄이 있을 때만** 받는다 — 이름만 같으면 남의 주문 알림이 간다(J8).
    ``order_id`` 가 없으면 프리랜서는 받지 않는다. 이름마다 보는 규칙은 :func:`_recipients_by_name` 한 벌이다.

    Args:
        db: SQLAlchemy 세션.
        target_manager_name: 담당 이름(여러 명이면 ``"김의종, 한용희"`` 처럼 이어 쓴 값 · 목록).
        order_id: 알림이 가리키는 주문 번호(없으면 None).

    Returns:
        user id 집합.
    """
    names = normalize_name_list(target_manager_name)
    if not names:
        return set()
    return set().union(*_recipients_by_name(db, names, order_id).values())


def receiving_manager_names(db, names: Sequence[str], order_id: Any) -> List[str]:
    """담당 이름 가운데 그 주문 알림을 담당 이름 경로로 **실제로 받는 사람이 있는** 것(2026-12-02 사장님 답 203).

    :func:`matching_manager_names` 는 켜진 계정 이름 · 켜진 프리랜서 맞출 이름과 맞는지만 본다. 그래서 켜진 프리랜서의 계정 이름만
    같은 남의 주문(그 주문에 연결 줄 없음)이나 협력사 계정 이름은 "맞는 이름"으로 남는데, 받는 사람 펼치기(:func:`manager_name_recipient_ids`)는
    그 사람들을 넣지 않아 아무도 못 받는다. 이 함수는 펼치기와 같은 규칙(:func:`_recipients_by_name`)으로 받는 사람이 있는 이름만 남긴다 —
    도면 알림이 남은 이름이 없으면 "담당 이름이 하나도 안 맞음"과 같이 영업팀 전체로 되돌릴 수 있게.

    Args:
        db: 세션(쿼리: 이름 1개 + 켜진 프리랜서 후보 이름이 있고 주문 번호가 있으면 연결 줄 1개).
        names: 정리한 담당 이름 목록(``normalize_name_list`` 결과).
        order_id: 알림이 가리키는 주문 번호(없으면 켜진 프리랜서 이름은 받는 사람이 없는 이름이다).

    Returns:
        남길 이름(입력 차례 그대로). 없으면 빈 목록.
    """
    if not names:
        return []
    reach = _recipients_by_name(db, names, order_id)
    return [name for name in names if reach.get(name)]


class LinkedFreelancer(NamedTuple):
    """그 주문에 연결 줄로 걸린 켜진 프리랜서 한 사람 — 담당 이름 경로에 넣을 맞출 이름과 걸린 관계들."""

    name: str
    relations: FrozenSet[str]


def linked_freelancers(db, order_id: Any, relations: Sequence[str],
                       already: Sequence[str] = ()) -> List[LinkedFreelancer]:
    """그 주문에 ``relations`` 연결 줄이 있는 켜진 프리랜서 — 담당 이름 경로에 더할 맞출 이름(2026-12-02 사장님 답 181 · 185 · 186).

    개인영업 주문은 프리랜서 이름이 발주사 칸에 들어가고 저장 훅이 ``ORDERER`` 줄을 만든다(FCOMM-01 §3.1 — 그 사람이 수수료 주인).
    켜진 프리랜서가 직접 등록한 주문에는 ``CREATOR`` 줄이 생긴다. 담당 칸 이름만 맞춰 보면 이 사람들이 빠진다. 판정은 이름 칸 글자를
    다시 읽지 않고 저장 훅이 만든 연결 줄로 한다(맞추는 규칙은 ``sales_commission.links.desired_links`` 한 벌). 어느 관계를 넣을지는
    알림마다 부르는 쪽이 정한다(도면 알림 = 발주사 · 직접 등록, 생산 불량 알림 = 발주사). 실제로 받는지는
    :func:`manager_name_recipient_ids` 가 그 주문의 연결 줄로 다시 본다.

    Args:
        db: 세션. 켜진 프리랜서가 없거나 주문 번호 · 관계가 없으면 쿼리 0, 있으면 1개(맞출 이름 표는 요청 · 트랜잭션 캐시).
        order_id: 알림이 가리키는 주문 번호(없으면 빈 목록).
        relations: 넣을 연결 관계(``sales_commission.links.REL_*``).
        already: 이미 남긴 담당 이름 — 그 사람이 맞출 이름이나 계정 이름으로 이미 들어 있으면 또 붙이지 않는다.

    Returns:
        사람 번호 차례 목록. 계정이 꺼졌거나 설정이 꺼진 프리랜서 · 협력사 계정 · 맞출 이름이 없는 사람은 없다.
    """
    oid, wanted = _int_or_none(order_id), sorted({str(rel) for rel in relations})
    if oid is None or not wanted:
        return []
    snapshot = cached_snapshot(db)
    if not snapshot.active_ids:
        return []
    relations_of, account_of = _linked_rows(db, oid, wanted, snapshot.active_ids)
    match_of = {int(uid): name for name, uid in snapshot.match_map.items()}
    taken_match = {normalize_name(n) for n in already}
    taken_account = set(already)
    out: List[LinkedFreelancer] = []
    for uid in sorted(relations_of):
        match = match_of.get(uid)
        if not match or match in taken_match or account_of[uid] in taken_account:
            continue
        out.append(LinkedFreelancer(match, frozenset(relations_of[uid])))
        taken_match.add(match)
    return out


def resolve_recipients_for_notification(db, notification) -> List[Tuple[int, str]]:
    """Notification row -> dedupe 된 (user_id, recipient_source) 목록.

    inactive 사용자는 제외한다. 넓은 경로 · 담당 이름 경로는 공통 규칙(:func:`broad_recipient_ids` ·
    :func:`manager_name_recipient_ids`)을 따른다. 한 사용자가 여러 경로에 해당하면 가장 구체적인
    경로(target_user > target_manager_name > target_team > target_role > target_all)를
    채택한다. 각 경로는 넓은 것부터 좁은 것 순으로 평가되어 뒤의 경로가 앞의 것을 덮어쓴다.

    :param db: SQLAlchemy 세션(scoped_session 또는 Session)
    :param notification: `models.Notification` 인스턴스
        (`target_role` 이 채워져 있으면 그 역할의 활성 사용자 전원이 수신자가 된다)
    :return: user_id 오름차순 정렬된 (user_id, recipient_source) 튜플 리스트
    """
    source_by_user: Dict[int, str] = {}

    ttype = (notification.target_type or '').strip().upper()
    if ttype == 'ALL':
        for uid in broad_recipient_ids(db):
            source_by_user[uid] = NotificationRecipientSource.TARGET_ALL

    role = (notification.target_role or '').strip().upper()
    if role:
        for uid in broad_recipient_ids(db, func.upper(User.role) == role):
            source_by_user[uid] = NotificationRecipientSource.TARGET_ROLE

    team_cond = team_condition(notification.target_team)
    if team_cond is not None:
        for uid in broad_recipient_ids(db, team_cond):
            source_by_user[uid] = NotificationRecipientSource.TARGET_TEAM

    # MULTI-MGR-01: 담당자 여러 명 알림은 "김의종, 한용희" 처럼 이어 넣는다. 프리랜서는 연결 줄이 있어야 받는다.
    for uid in manager_name_recipient_ids(db, notification.target_manager_name, notification.order_id):
        source_by_user[uid] = NotificationRecipientSource.TARGET_MANAGER_NAME

    if notification.target_user_id is not None:
        active = db.query(User.id).filter(
            User.id == notification.target_user_id, User.is_active == True  # noqa: E712
        ).first()
        if active is not None:
            source_by_user[int(notification.target_user_id)] = (
                NotificationRecipientSource.TARGET_USER
            )

    return sorted(source_by_user.items())


def fan_out_new_notification(
    db,
    notification,
    actor_user_id: Optional[int] = None,
    *,
    skip_admins: bool = False,
) -> List[NotificationUserState]:
    """새 Notification 의 수신자 state 를 생성하고 'created' audit event 를 기록.

    반드시 `notification` 이 flush 되어 id 가 있는 상태에서 호출한다. state 생성과
    event 기록은 호출자의 트랜잭션에 그대로 참여한다(별도 commit 하지 않음). 알림 생성과
    같은 트랜잭션으로 묶여, state 없는 고아 알림 row 가 남지 않게 한다.

    :param db: SQLAlchemy 세션
    :param notification: id 가 채워진 `models.Notification` 인스턴스
    :param actor_user_id: 알림을 만든 사용자 id(감사용, 선택)
    :param skip_admins: True 면 관리자(``role == 'ADMIN'``)는 팀 · 이름 경로에 걸려도 받지 않는다(생산 변경 알림 —
        사장님 2026-12-14 "관리자는 생산 관련 알람 안 받게").
    :return: 이번 호출에서 신규 생성된 NotificationUserState 리스트
    """
    recipients = resolve_recipients_for_notification(db, notification)
    source_by_user = dict(recipients)
    if skip_admins and source_by_user:
        admins = {int(uid) for (uid,) in db.query(User.id).filter(User.id.in_(list(source_by_user)), User.role == 'ADMIN')}
        source_by_user = {uid: src for uid, src in source_by_user.items() if uid not in admins}
    created = ensure_user_states(db, notification, source_by_user)
    for state in created:
        db.add(
            NotificationEvent(
                notification_id=notification.id,
                user_state_id=state.id,
                actor_user_id=actor_user_id,
                recipient_user_id=state.user_id,
                event_type=NotificationEventType.CREATED,
            )
        )
    db.flush()
    return created
