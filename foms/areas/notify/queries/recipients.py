"""알림을 받을 사람을 DB 에서 찾고 받는 사람 줄을 만든다."""

from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

from sqlalchemy import func, or_

from foms.services.notifications.choice_catalog import users_who_turned_off
from foms.services.notifications.muted_teams import muted_user_ids, push_exempt
from foms.services.orders.order_mutation_policy import _TEAM_NORMALIZE, normalize_team
from foms.services.sales_commission.links import cached_snapshot
from foms.services.sales_commission.names import normalize_name
from models import NotificationUserState, OrderFreelancerLink, User

# 넓은 경로(전체·role·팀·담당자 이름)는 우리 직원만 받는다. 외부 협력사 계정은
# target_user_id 로 직접 지정한 알림만 받는다(이름이 우연히 같아도 내부 알림이 새지 않게).
INTERNAL_USERS_ONLY = User.partner_org_id.is_(None)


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

    협력사 계정과 켜진 프리랜서는 뺀다. 조건을 여러 개 주면 모두 맞아야 한다.

    Args:
        db: SQLAlchemy 세션.
        *conditions: ``User`` 에 거는 SQL 조건(없으면 켜진 우리 직원 전체).

    Returns:
        user id 집합.
    """
    rows = db.query(User.id).filter(
        User.is_active == True, INTERNAL_USERS_ONLY, *conditions  # noqa: E712 — SQL 조건이라 is True 로 쓸 수 없다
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
    **그 주문에 연결 줄이 있을 때만** 받는다 — 이름만 같으면 남의 주문 알림이 간다. ``order_id`` 가 없으면 프리랜서는 받지 않는다.

    Args:
        db: SQLAlchemy 세션(쿼리: 이름 1개 + 켜진 프리랜서 후보가 있고 주문 번호가 있으면 연결 줄 1개 — 맞출 이름 표는 캐시).
        names: 정리한 담당 이름 목록(비어 있지 않다).
        order_id: 알림이 가리키는 주문 번호(없으면 None).

    Returns:
        ``{이름: 받는 user id 집합}`` — 아무도 안 닿는 이름은 빈 집합.
    """
    rows = db.query(User.id, User.name).filter(
        User.name.in_(names), User.is_active == True, INTERNAL_USERS_ONLY  # noqa: E712 — SQL 조건이라 is True 로 쓸 수 없다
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
            User.is_active == True,  # noqa: E712 — SQL 조건이라 is True 로 쓸 수 없다
            INTERNAL_USERS_ONLY,
        )
        .distinct()
        .all()
    )}
    return {name: staff[name] | (candidates[name] & linked) for name in names}


def matching_manager_names(db, names: Sequence[str]) -> List[str]:
    """담당 이름 가운데 담당 이름 경로에 넣을 것 — 켜진 계정 이름과 같거나, 계정이 켜진 프리랜서의 맞출 이름과 같은 것.

    알림을 만드는 쪽이 ``target_manager_name`` 에 남길 이름을 고를 때 쓴다(생산 불량 알림 ``production_defect_notice.sales_names`` ·
    주문 번호 없이 부른 도면 알림 ``drawing_notice_target`` — 주문 번호가 있는 도면 알림은 :func:`receiving_manager_names`).
    켜진 프리랜서는 계정 이름이 아니라 설정의 맞출 이름으로 주문에 걸리므로 맞출 이름도 남긴다 — 버리면 그 담당이 "안 맞는 이름"이 되어 정작 담당 프리랜서가 못 받는다. 실제로 받는지는 :func:`manager_name_recipient_ids`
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
    rows = db.query(User.id, User.name).filter(condition, User.is_active == True).all()  # noqa: E712 — SQL 조건이라 is True 로 쓸 수 없다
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
            User.is_active == True,  # noqa: E712 — SQL 조건이라 is True 로 쓸 수 없다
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
    # 관리자가 사용자 수정 화면에서 이 알림 줄을 끈 사람도 받지 않는다(choice_catalog).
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
