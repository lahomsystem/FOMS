"""알림 수신자 resolver 서비스 (Phase 0A).

공유 `Notification` row 하나가 도달할 수신 사용자 목록을 per-source 로 산출하고,
`notification_user_states` row를 idempotent 하게 생성한다.

resolve 로직은 `foms.api.notifications._build_user_notification_filter`(사용자가 어떤
알림을 볼 수 있는지 판단하는 정방향 필터)의 **역방향**과 일치한다:
- target_user_id            -> 'target_user'
- target_type == 'ALL'      -> 활성 사용자 전체 'target_all'
- target_role (역할 일치)     -> 해당 역할 활성 사용자 'target_role'
- target_team (팀 일치)      -> 팀 활성 사용자 'target_team'
- target_manager_name 일치   -> 활성 사용자 'target_manager_name'

정방향 필터가 ADMIN 을 "전체 열람"으로 처리하는 것(read-path 관심사)은 여기서 상태를
물질화하지 않는다. 관리자에게 모든 알림 state 를 만드는 팬아웃은 의도가 아니며,
관리자는 위 5가지 경로(직접 지정/ALL/역할/팀/이름)로만 state 를 가진다.
`target_role` 경로(NOTIF-ROLE-01)는 "관리자 전원에게" 같은 사건을 수신자 수만큼의
Notification row 로 복제하지 않기 위한 것으로, 알림을 만든 쪽이 역할을 **명시**했을
때만 동작한다(암묵적인 ADMIN 팬아웃이 아니다).

받는 사람 공통 규칙(FCOMM-01 겹 5 · 검수 원장 A4) — 이 파일의 :func:`broad_recipient_ids` ·
:func:`manager_name_recipient_ids` 두 함수가 정본이다. state 줄(종 · 폰 알림)을 만드는
:func:`resolve_recipients_for_notification` 과 실시간 소켓 전송 · 배지 무효화 대상을 고르는
``foms.api.notifications.resolve_notification_recipient_user_ids`` 가 둘 다 이 두 함수만 쓴다.

- 넓은 경로(전체 · 역할 · 팀)는 우리 직원만 받는다. 협력사 계정(:data:`INTERNAL_USERS_ONLY`)과
  켜진 프리랜서는 뺀다.
- 담당 이름 경로는 이름이 같은 직원이 받는다. 켜진 프리랜서는 이름만으로는 받지 않는다 — 그 주문에
  연결 줄(``order_freelancer_links``)이 있어야 받는다(J8). 주문을 모르면 프리랜서는 받지 않는다.
- 사람 지정(``target_user_id``) 경로는 그대로다(배정 알림 · 차감 알림이 이 길로 간다).
- 알림을 만드는 쪽이 담당 이름 칸에 남길 이름을 고를 때는 :func:`matching_manager_names` 를 쓴다 — 계정 이름만 맞춰 보면
  맞출 이름으로 걸린 프리랜서가 빠진다(2026-12-02). 받는 사람이 없으면 영업팀 전체로 되돌리는 도면 알림은 그 주문에서 실제로 받는
  사람이 있는 이름만 남긴다(:func:`receiving_manager_names` — 펼치기와 같은 규칙, 사장님 답 203).
- 담당 칸에 이름이 없어도 그 주문에 연결 줄로 걸린 켜진 프리랜서는 받는다 — :func:`linked_freelancers` 가 그 주문의 연결 줄로
  맞출 이름을 더한다. 도면 알림은 발주사 · 직접 등록 줄(2026-12-02 사장님 답 181 · 186), 생산 불량 알림은 발주사 줄(답 185).

스펙: docs/specs/2026-11-06-freelancer-sales-commission_SPEC.md §6.3 겹 5
시험: tests/security/test_freelancer_notifications.py
"""
from typing import Any, Dict, FrozenSet, Iterable, List, NamedTuple, Optional, Sequence, Set, Tuple

from sqlalchemy import func, or_

from foms.services.orders.order_mutation_policy import _TEAM_NORMALIZE, normalize_team
from foms.services.orders.manager_names import normalize_name_list
from foms.services.sales_commission.links import cached_snapshot
from foms.services.sales_commission.names import normalize_name
from foms.services.notifications.choice_catalog import users_who_turned_off
from foms.services.notifications.muted_teams import muted_user_ids, push_exempt
from models import (
    NotificationEvent,
    NotificationEventType,
    NotificationRecipientSource,
    NotificationUserState,
    OrderFreelancerLink,
    User,
)

# PARTNER-01: 넓은 경로(전체·role·팀·담당자 이름)는 우리 직원만 받는다. 외부 협력사 계정은
# target_user_id 로 직접 지정한 알림만 받는다(이름이 우연히 같아도 내부 알림이 새지 않게).
INTERNAL_USERS_ONLY = User.partner_org_id.is_(None)

# 우선순위: 더 구체적인 경로가 낮은 우선순위를 덮어쓴다.
_SOURCE_ORDER = (
    NotificationRecipientSource.TARGET_ALL,
    NotificationRecipientSource.TARGET_ROLE,
    NotificationRecipientSource.TARGET_TEAM,
    NotificationRecipientSource.TARGET_MANAGER_NAME,
    NotificationRecipientSource.TARGET_USER,
)


def expand_team_codes(team: str) -> Tuple[str, ...]:
    """팀 코드 하나를 "그 팀으로 정규화되는 모든 원본 표기"로 넓힌다.

    권한 판정은 legacy 표기 ``MEASURE`` 를 ``SALES`` 로 정규화한다
    (:data:`foms.services.orders.order_mutation_policy._TEAM_NORMALIZE`). 수신자 조회가
    ``User.team == 'SALES'`` 로만 찾으면 MEASURE 표기 영업 계정이 영업 대상 알림에서
    조용히 빠진다. 규칙 사본을 두지 않도록 정규화 표를 원천에서 그대로 읽는다.

    Args:
        team: 원본 팀 코드(대소문자·공백 무관).

    Returns:
        정규화된 팀 코드로 시작하는 tuple. 예: ``'SALES'`` → ``('SALES', 'MEASURE')``.
        빈 값이면 빈 tuple.
    """
    normalized = normalize_team(team)
    if not normalized:
        return ()
    aliases = tuple(
        sorted(raw for raw, target in _TEAM_NORMALIZE.items() if target == normalized and raw != normalized)
    )
    return (normalized,) + aliases


def team_condition(team: Any):
    """팀 경로 SQL 조건 — 그 팀으로 정규화되는 모든 표기(:func:`expand_team_codes`). 빈 팀이면 None."""
    codes = expand_team_codes(team or "")
    return func.upper(User.team).in_(codes) if codes else None


def active_freelancer_ids(db) -> frozenset:
    """켜진 프리랜서 id 묶음 — 요청 안이면 한 번만 읽는다(주문 저장 훅과 같은 캐시)."""
    return cached_snapshot(db).active_ids


def broad_recipient_ids(db, *conditions) -> Set[int]:
    """넓은 경로(전체 · 역할 · 팀 · 관리자 포함) 받는 사람 — 켜진 우리 직원 중 조건에 맞는 사람.

    협력사 계정과 켜진 프리랜서는 뺀다(FCOMM-01 겹 5). 조건을 여러 개 주면 모두 맞아야 한다.

    Args:
        db: SQLAlchemy 세션.
        *conditions: ``User`` 에 거는 SQL 조건(없으면 켜진 우리 직원 전체).

    Returns:
        user id 집합.
    """
    rows = db.query(User.id).filter(
        User.is_active == True, INTERNAL_USERS_ONLY, *conditions  # noqa: E712
    ).yield_per(500)
    ids = {int(uid) for (uid,) in rows}
    if not ids:
        return ids
    return ids - active_freelancer_ids(db)


def _int_or_none(value: Any) -> Optional[int]:
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _recipients_by_name(db, names: Sequence[str], order_id: Any) -> Dict[str, Set[int]]:
    """담당 이름 하나하나가 담당 이름 경로로 닿는 사람 — :func:`manager_name_recipient_ids` · :func:`receiving_manager_names` 의 한 벌 규칙.

    이름이 같은 켜진 우리 직원(협력사 아님)이 받는다. 켜진 프리랜서는 이름(계정 이름 또는 설정의 맞출 이름)이 그 이름이고
    **그 주문에 연결 줄이 있을 때만** 받는다 — 이름만 같으면 남의 주문 알림이 간다(J8). ``order_id`` 가 없으면 프리랜서는 받지 않는다.

    Args:
        db: SQLAlchemy 세션(쿼리: 이름 1개 + 켜진 프리랜서 후보가 있고 주문 번호가 있으면 연결 줄 1개 — 맞출 이름 표는 캐시).
        names: 정리한 담당 이름 목록(비어 있지 않다).
        order_id: 알림이 가리키는 주문 번호(없으면 None).

    Returns:
        ``{이름: 받는 user id 집합}`` — 아무도 안 닿는 이름은 빈 집합.
    """
    rows = db.query(User.id, User.name).filter(
        User.name.in_(names), User.is_active == True, INTERNAL_USERS_ONLY  # noqa: E712
    ).yield_per(500)
    accounts: Dict[str, Set[int]] = {}
    for uid, account_name in rows:
        accounts.setdefault(str(account_name), set()).add(int(uid))
    snapshot = cached_snapshot(db)
    freelancers = snapshot.active_ids
    staff = {name: accounts.get(name, set()) - freelancers for name in names}
    oid = _int_or_none(order_id)
    if not freelancers or oid is None:
        return staff
    match_uid = {name: snapshot.match_map.get(normalize_name(name)) for name in names}
    candidates = {name: (accounts.get(name, set()) & freelancers) | ({match_uid[name]} if match_uid[name] else set())
                  for name in names}
    wanted = set().union(*candidates.values())
    if not wanted:
        return staff
    linked = {int(uid) for (uid,) in (
        db.query(OrderFreelancerLink.user_id)
        .join(User, User.id == OrderFreelancerLink.user_id)
        .filter(
            OrderFreelancerLink.order_id == oid,
            OrderFreelancerLink.user_id.in_(sorted(wanted)),
            User.is_active == True,  # noqa: E712
            INTERNAL_USERS_ONLY,
        )
        .distinct()
        .all()
    )}
    return {name: staff[name] | (candidates[name] & linked) for name in names}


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


def matching_manager_names(db, names: Sequence[str]) -> List[str]:
    """담당 이름 가운데 담당 이름 경로에 넣을 것 — 켜진 계정 이름과 같거나, 계정이 켜진 프리랜서의 맞출 이름과 같은 것.

    알림을 만드는 쪽이 ``target_manager_name`` 에 남길 이름을 고를 때 쓴다(생산 불량 알림 ``production_defect_notice.sales_names`` ·
    주문 번호 없이 부른 도면 알림 ``drawing_notice_target`` — 주문 번호가 있는 도면 알림은 :func:`receiving_manager_names`).
    켜진 프리랜서는 계정 이름이 아니라 설정의 맞출 이름으로 주문에 걸리므로(J8) 맞출 이름도 남긴다 — 버리면 그 담당이 "안 맞는 이름"이 되어 정작 담당 프리랜서가 못 받는다. 실제로 받는지는 :func:`manager_name_recipient_ids`
    가 그 주문의 연결 줄로 다시 본다. 계정 이름 맞추기는 예전 그대로다(켜진 계정 모두).

    Args:
        db: 세션(쿼리 1개 — 맞출 이름 표는 요청 · 트랜잭션 캐시 :func:`cached_snapshot`).
        names: 정리한 담당 이름 목록(``normalize_name_list`` · ``order_manager_names`` 결과).

    Returns:
        남길 이름(입력 차례 그대로). 없으면 빈 목록.
    """
    if not names:
        return []
    match_map = cached_snapshot(db).match_map
    freelancer_of = {name: match_map[normalize_name(name)] for name in names if normalize_name(name) in match_map}
    condition = User.name.in_(names)
    if freelancer_of:
        condition = or_(condition, User.id.in_(sorted(set(freelancer_of.values()))))
    rows = db.query(User.id, User.name).filter(condition, User.is_active == True).all()  # noqa: E712
    account_names = {str(name) for _uid, name in rows}
    active_ids = {int(uid) for uid, _name in rows}
    return [name for name in names if name in account_names or freelancer_of.get(name) in active_ids]


def _linked_rows(db, order_id: int, relations: Sequence[str],
                 active_ids: Iterable[int]) -> Tuple[Dict[int, Set[str]], Dict[int, Any]]:
    """그 주문의 ``relations`` 연결 줄 가운데 켜진 프리랜서(계정도 켜짐, 협력사 아님) 것 → ``(사람별 관계들, 사람별 계정 이름)``. 쿼리 1개."""
    rows = (
        db.query(OrderFreelancerLink.user_id, User.name, OrderFreelancerLink.relation)
        .join(User, User.id == OrderFreelancerLink.user_id)
        .filter(
            OrderFreelancerLink.order_id == order_id,
            OrderFreelancerLink.relation.in_(list(relations)),
            OrderFreelancerLink.user_id.in_(sorted(active_ids)),
            User.is_active == True,  # noqa: E712
            INTERNAL_USERS_ONLY,
        )
        .all()
    )
    relations_of: Dict[int, Set[str]] = {}
    account_of: Dict[int, Any] = {}
    for uid, account_name, relation in rows:
        relations_of.setdefault(int(uid), set()).add(str(relation))
        account_of[int(uid)] = account_name
    return relations_of, account_of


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


def ensure_user_states(
    db,
    notification,
    recipient_source_map: Iterable[Tuple[int, str]],
    read_at_by_user: Dict[int, object] = None,
) -> List[NotificationUserState]:
    """(notification_id, user_id) 충돌 시 no-op 인 idempotent state 생성 헬퍼.

    이미 존재하는 (notification, user) 조합은 건드리지 않고, 신규 조합만
    `NotificationUserState` 로 추가한다. 반환값은 이번 호출에서 신규 생성된 row 목록이며
    `db.flush()` 후이므로 각 row 의 id 가 채워져 있다.

    :param db: SQLAlchemy 세션
    :param notification: `models.Notification` 인스턴스
    :param recipient_source_map: (user_id, recipient_source) 반복자 또는 dict.items()
    :param read_at_by_user: {user_id: read_at datetime} — 신규 state 의 초기 read_at
    :return: 신규 생성된 NotificationUserState 리스트
    """
    read_at_by_user = read_at_by_user or {}
    recipient_source_map = dict(recipient_source_map)
    muted = muted_user_ids(db, recipient_source_map.keys())  # 시공팀은 알림을 받지 않는다(muted_teams)
    if push_exempt(getattr(notification, "notification_type", None)):  # 배정 · 휴무 결정은 시공팀도 폰으로 받는다
        muted = set()
    # 관리자가 사용자 수정 화면에서 이 알림 줄을 끈 사람도 받지 않는다(choice_catalog — 설계서 2026-12-18 §6-1).
    muted = set(muted) | users_who_turned_off(db, recipient_source_map.keys(), getattr(notification, "notification_type", None))
    existing = {
        int(uid)
        for (uid,) in db.query(NotificationUserState.user_id).filter(
            NotificationUserState.notification_id == notification.id
        )
    }
    created: List[NotificationUserState] = []
    for user_id, source in recipient_source_map.items():
        uid = int(user_id)
        if uid in existing or uid in muted:
            continue
        state = NotificationUserState(
            notification_id=notification.id,
            user_id=uid,
            recipient_source=source,
            read_at=read_at_by_user.get(uid),
        )
        db.add(state)
        created.append(state)
        existing.add(uid)
    db.flush()
    return created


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
