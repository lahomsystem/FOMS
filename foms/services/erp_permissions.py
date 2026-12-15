"""ERP Order edit-permission helpers and decorators."""

from __future__ import annotations

import json
import re
import weakref
from functools import wraps
from typing import Any, Callable

from flask import jsonify, session

from foms.services.auth.freelancer_lists import freelancer_mine_sql_filter, freelancer_order_related, is_list_freelancer
from foms.services.orders.order_mutation_policy import normalize_team, team_has_capability
from foms.services.orders.manager_names import order_manager_match_names
from foms.services.shipment.main_installers import MAIN_INSTALLERS_KEY
from foms.web.auth import get_user_by_id

ERP_EDIT_ALLOWED_TEAMS = ("CS", "SALES")
_MINE_SCOPE_BY_TEAM = {
    "DRAWING": "drawing",
    "SALES": "sales",
    "MEASURE": "sales",
    "CS": "sales",
    "ACCOUNTING": "sales",  # 회계팀은 CS 와 같은 업무 범위(2026-09-03)
    "CONSTRUCTION": "construction",
}

# LIKE 와일드카드 이스케이프 패턴 (PostgreSQL escape char = '\')
_LIKE_ESCAPE_RE = re.compile(r"([%_\\])")

__all__ = [
    "build_mine_sql_filter",
    "mine_membership_clause",
    "is_doc_scan_mine_cond",
    "can_act_construction",
    "can_edit_erp",
    "can_edit_erp_construction",
    "erp_edit_required",
    "erp_construction_edit_required",
    "can_edit_shipment",
    "shipment_edit_required",
]


def _escape_like(value: str) -> str:
    """Escape wildcard characters in SQL LIKE patterns."""
    return _LIKE_ESCAPE_RE.sub(r"\\\1", value)


def _current_dialect_name() -> str:
    """Return the active SQLAlchemy dialect name when available."""
    try:
        from db import db_session

        bind = db_session.get_bind()
        return getattr(getattr(bind, "dialect", None), "name", "") or ""
    except Exception:
        return ""


def _json_string_token_condition(expr: Any, value: str, *, dialect_name: str) -> Any:
    """Match one complete JSON string value, including SQLite unicode escapes."""
    from sqlalchemy import String, cast, or_

    candidates = [f'"{value}"']
    if dialect_name == "sqlite":
        escaped_value = json.dumps(value, ensure_ascii=True)[1:-1]
        escaped_token = f'"{escaped_value}"'
        if escaped_token not in candidates:
            candidates.append(escaped_token)
    conditions = [
        cast(expr, String).ilike(  # perf-ok: ix_orders_structured_data_text_trgm
            f"%{_escape_like(candidate)}%",
            escape="\\",
        )
        for candidate in candidates
    ]
    return or_(*conditions) if len(conditions) > 1 else conditions[0]


def _json_int_array_condition(expr: Any, value: int) -> Any:
    """Match an integer JSON-array member without substring collisions (1 vs 10)."""
    from sqlalchemy import String, cast, or_

    text_expr = cast(expr, String)
    patterns = (
        f"%[{value}]%",
        f"%[{value},%",
        f"%, {value},%",
        f"%, {value}]%",
        f"%,{value},%",
        f"%,{value}]%",
    )
    return or_(*(text_expr.ilike(pattern, escape="\\") for pattern in patterns))  # perf-ok: ix_orders_sd_sales_ids_trgm


def resolve_mine_scope_for_user(user: Any) -> str:
    """Map the user's operational team to the matching ERP assignment domain."""
    if (getattr(user, "role", None) or "").strip().upper() == "ADMIN":
        return "all"
    team = (getattr(user, "team", None) or "").strip().upper()
    return _MINE_SCOPE_BY_TEAM.get(team, "all")


def _normalized_identity_values(user: Any) -> set[str]:
    values = set()
    for raw in (getattr(user, "name", None), getattr(user, "username", None)):
        value = str(raw or "").strip().lower()
        if value:
            values.add(value)
    return values


def _normalized_int_values(values: Any) -> set[int]:
    result = set()
    raw_values = values if isinstance(values, (list, tuple, set)) else [values]
    for raw in raw_values:
        if raw is None:
            continue
        try:
            result.add(int(raw))
        except (TypeError, ValueError):
            continue
    return result


def _assignment_names(values: Any) -> set[str]:
    names = set()
    raw_values = values if isinstance(values, (list, tuple, set)) else [values]
    for raw in raw_values:
        if raw is None:
            continue
        if isinstance(raw, dict):
            candidates = (raw.get("name"), raw.get("username"))
        else:
            candidates = (raw,)
        for candidate in candidates:
            value = str(candidate or "").strip().lower()
            if value:
                names.add(value)
    return names


def _assignment_ids(values: Any) -> set[int]:
    ids = set()
    raw_values = values if isinstance(values, (list, tuple, set)) else [values]
    for raw in raw_values:
        if not isinstance(raw, dict):
            continue
        ids.update(_normalized_int_values(raw.get("user_id", raw.get("id"))))
    return ids


#: 관리자가 직접 처리하는 지사 담당 이름 — 관리자의 '내 할 일만' 필터에 본인 담당과 함께 넣는다
#: (도면 알림 ``ADMIN_HANDLED_MANAGER_KEYWORD`` 와 같은 정책, 2026-10-19 사용자 요청).
ADMIN_EXTRA_MINE_MANAGER_NAME = "양산지사"
#: 협력사 주문(``partner_org_id`` 있음)의 담당은 협력사 직원이라 우리 직원 '내 할 일만'에
#: 안 걸린다 — 관리자에게는 협력사 주문 전부를 함께 넣는다(2026-10-26 사용자 결정).


def _is_admin_user(user: Any) -> bool:
    return str(getattr(user, "role", "") or "").strip().upper() == "ADMIN"


def is_order_related_to_user(order: Any, user: Any, *, scope: str | None = None) -> bool:
    """Return whether an order is explicitly assigned to the user in the requested domain."""
    if not order or not user:
        return False
    if is_list_freelancer(user):  # FCOMM-01 §6.1: 프리랜서는 연결 표 하나만(이름 · 담당 id 판정 안 씀)
        return freelancer_order_related(user, order)

    identities = _normalized_identity_values(user)
    try:
        user_id = int(getattr(user, "id", None))
    except (TypeError, ValueError):
        user_id = None
    if not identities and user_id is None:
        return False

    structured_data = getattr(order, "structured_data", None)
    sd = structured_data if isinstance(structured_data, dict) else {}
    assignments = sd.get("assignments") if isinstance(sd.get("assignments"), dict) else {}
    parties = sd.get("parties") if isinstance(sd.get("parties"), dict) else {}
    workflow = sd.get("workflow") if isinstance(sd.get("workflow"), dict) else {}
    shipment = sd.get("shipment") if isinstance(sd.get("shipment"), dict) else {}
    manager = parties.get("manager") if isinstance(parties.get("manager"), dict) else {}
    current_quest = (
        workflow.get("current_quest")
        if isinstance(workflow.get("current_quest"), dict)
        else {}
    )

    manager_names = {
        str(getattr(order, "manager_name", None) or "").strip().lower(),
        str(manager.get("name") or "").strip().lower(),
        str(current_quest.get("owner_person") or "").strip().lower(),
    }
    # MULTI-MGR-01: 담당자 여러 명 — 대표 아닌 담당자도 "내 주문"이다.
    manager_names.update(order_manager_match_names(sd))
    manager_names.discard("")

    sales_ids = _normalized_int_values(assignments.get("sales_assignee_user_ids"))
    nested_drawing_assignees = assignments.get("drawing_assignees")
    top_level_drawing_assignees = sd.get("drawing_assignees")
    drawing_ids = _normalized_int_values(assignments.get("drawing_assignee_user_ids"))
    drawing_ids.update(_assignment_ids(nested_drawing_assignees))
    drawing_ids.update(_assignment_ids(top_level_drawing_assignees))
    drawing_names = _assignment_names(nested_drawing_assignees)
    drawing_names.update(_assignment_names(top_level_drawing_assignees))
    # AS 접수가 시공자 칸을 비워도 본 시공 기사는 자기 주문이다(설계서 2026-12-15-as-main-installer §2.2).
    construction_names = _assignment_names(shipment.get("construction_workers")) | _assignment_names(
        shipment.get(MAIN_INSTALLERS_KEY)
    )

    manager_match = bool(identities & manager_names) or (
        _is_admin_user(user)
        and (
            ADMIN_EXTRA_MINE_MANAGER_NAME.lower() in manager_names
            or getattr(order, "partner_org_id", None) is not None
        )
    )
    sales_match = manager_match or (user_id is not None and user_id in sales_ids)
    drawing_match = bool(identities & drawing_names) or (
        user_id is not None and user_id in drawing_ids
    )
    construction_match = manager_match or bool(identities & construction_names)

    selected_scope = (scope or resolve_mine_scope_for_user(user)).strip().lower()
    matches = {
        "sales": sales_match,
        "drawing": drawing_match,
        "construction": construction_match,
        "all": sales_match or drawing_match or construction_match,
    }
    return matches.get(selected_scope, matches["all"])



# 도면 문서 전체 ILIKE 갈래(무거운 조건) 표시. 구조 추측 대신 ``build_mine_sql_filter`` 가
# 만들 때 여기에 등록한다. 범위 있는 화면(HYBRID)에서 이 조건만 바깥 OR 로 남긴다.
_DOC_SCAN_CONDS: "weakref.WeakSet[Any]" = weakref.WeakSet()


def _mark_doc_scan_cond(cond: Any) -> Any:
    """무거운(문서 전체 ILIKE) 조건으로 표시하고 그대로 돌려준다."""
    _DOC_SCAN_CONDS.add(cond)
    return cond


def is_doc_scan_mine_cond(cond: Any) -> bool:
    """``build_mine_sql_filter`` 가 무거운 조건으로 표시한 객체인지."""
    try:
        return cond in _DOC_SCAN_CONDS
    except TypeError:
        return False


def mine_membership_clause(conds: list[Any], scope_conds: list[Any] | None = None) -> Any | None:
    """``build_mine_sql_filter`` 조건 목록을 "주문 번호 UNION 멤버십" 하나로 묶는다.

    ``or_(*conds)`` 는 플래너가 trgm 인덱스를 못 써 ERP 행마다 JSONB 를 여러 번 푼다.
    조건마다 별칭 ``orders_mine`` 에서 id 를 뽑아 UNION 하고 ``Order.id IN (...)`` 로만
    본다 — 갈래마다 자기 인덱스를 탄다(설계서 docs/specs/2026-10-06-nav-badge-count-query_SPEC.md).
    행 집합은 ``or_(*conds)`` 와 같다. 빈 목록이면 None — 빈 조건의 의미(필터 없음/0건)는
    호출부가 정한다.

    ``scope_conds`` (HYBRID, 설계서 docs/specs/2026-10-07-mine-filter-scoped-screens_SPEC.md):
    바깥 쿼리의 범위 술어(보통 mine 직전 ``query.whereclause``). 주어지면 가벼운 갈래마다
    범위를 별칭으로 옮겨 함께 넣고, 무거운 조건(``is_doc_scan_mine_cond``)은 원본 그대로
    바깥 ``OR`` 로 붙인다. 바깥에 같은 범위가 있으므로 결과 집합은 ``or_(*conds)`` 와 같다.
    None 이면 기존 동작 그대로.
    """
    if not conds:
        return None
    from sqlalchemy import or_, select, union
    from sqlalchemy.sql.util import ClauseAdapter

    from foms.persistence.main.models import Order

    om = Order.__table__.alias("orders_mine")
    adapter = ClauseAdapter(om)
    if scope_conds is None:
        branches = [select(om.c.id).where(adapter.traverse(cond)) for cond in conds]
        return Order.id.in_(union(*branches))

    scope = [adapter.traverse(s) for s in scope_conds if s is not None]
    light = [c for c in conds if not is_doc_scan_mine_cond(c)]
    heavy = [c for c in conds if is_doc_scan_mine_cond(c)]
    parts: list[Any] = []
    if light:
        branches = [select(om.c.id).where(*scope, adapter.traverse(cond)) for cond in light]
        parts.append(Order.id.in_(union(*branches)))
    parts.extend(heavy)
    return parts[0] if len(parts) == 1 else or_(*parts)


def build_mine_sql_filter(user: Any, scope: str | None = None) -> list[Any]:
    """Return SQLAlchemy OR conditions for the user's ERP ownership filter.

    Args:
        user: 현재 사용자.
        scope: "내 항목"을 좁힐 이해관계자 역할. 생략하면 로그인 사용자의
            운영 팀에 맞는 역할을 사용한다.
            ``"all"`` — 모든 역할 union.
            ``"sales"`` — 영업 담당(소유자=manager/parties.manager/quest.owner_person
                + assignments.sales_assignee_user_ids).
            ``"construction"`` — 시공 담당(소유자=manager + shipment.construction_workers).
            ``"drawing"`` — 도면 담당(assignments/top-level drawing_assignees
                + drawing_assignee_user_ids).
                도면담당은 보통 영업(manager)과 다른 사람이라 manager는 제외한다.

    영업·시공은 담당자가 주문 manager로 기록되므로 소유자(manager) 신호를 포함한다.
    construction_workers는 외주 기사일 수 있어 단독으로는 본인 건을 누락(undercount)한다.
    새 역할 scope 추가 시 그 역할의 배정 필드가 manager인지 assignee인지 먼저 확인할 것.

    scope="all"은 기존 union 계약 보존: conds[0]은 manager_name ilike, 그룹 합산 개수 동일.
    """
    from foms.persistence.main.models import Order

    if is_list_freelancer(user):  # FCOMM-01 §6.1: 프리랜서 "내 주문" = 연결 표 하나(scope 무관)
        return freelancer_mine_sql_filter(user)
    dialect_name = _current_dialect_name()
    u_name = (user.name or "").strip()
    u_username = (user.username or "").strip()
    u_id_str = str(user.id) if getattr(user, "id", None) else ""

    manager_conds: list[Any] = []  # 영업/소유자 (manager_name, parties.manager, quest.owner_person)
    sales_conds: list[Any] = []  # sales_assignee_user_ids (id)
    drawing_conds: list[Any] = []  # drawing_assignees(name) + drawing_assignee_user_ids(id)
    construction_conds: list[Any] = []  # shipment.construction_workers (name)

    def _add_name_group(value: str) -> None:
        safe = _escape_like(value)
        manager_conds.append(Order.manager_name.ilike(safe, escape="\\"))  # perf-ok: ix_orders_manager_name_trgm
        manager_conds.append(_json_string_token_condition(Order.structured_data["parties"]["manager"]["name"], value, dialect_name=dialect_name))
        # MULTI-MGR-01: 대표가 아닌 담당자는 names 배열에만 있다.
        manager_conds.append(_json_string_token_condition(Order.structured_data["parties"]["manager"]["names"], value, dialect_name=dialect_name))
        manager_conds.append(_json_string_token_condition(Order.structured_data["workflow"]["current_quest"]["owner_person"], value, dialect_name=dialect_name))
        construction_conds.append(_json_string_token_condition(Order.structured_data["shipment"]["construction_workers"], value, dialect_name=dialect_name))
        # AS 접수가 시공자 칸을 비워도 본 시공 기사의 내 주문 · 완료 탭에 남는다(ix_orders_sd_main_installers_trgm).
        construction_conds.append(_json_string_token_condition(Order.structured_data["shipment"][MAIN_INSTALLERS_KEY], value, dialect_name=dialect_name))
        drawing_conds.append(_json_string_token_condition(Order.structured_data["assignments"]["drawing_assignees"], value, dialect_name=dialect_name))
        # 옛 최상위 drawing_assignees 칸만 본다. 예전엔 문서 전체 ILIKE 를 AND 로 앞에 붙였는데(색인 선필터 의도)
        # 영업 이름처럼 거의 모든 주문 문서에 있는 이름이면 색인이 못 거르고 행마다 문서를 풀어
        # 질의 하나가 220ms 였다(2026-10-22 운영, ADMIN). 칸 조건만으로 결과가 같다(운영 62조합 차이 0).
        drawing_conds.append(_json_string_token_condition(Order.structured_data["drawing_assignees"], value, dialect_name=dialect_name))

    if u_name:
        _add_name_group(u_name)
    if u_username and _escape_like(u_username) != _escape_like(u_name):
        _add_name_group(u_username)
    if _is_admin_user(user) and _escape_like(ADMIN_EXTRA_MINE_MANAGER_NAME) not in {_escape_like(u_name), _escape_like(u_username)}:
        branch = ADMIN_EXTRA_MINE_MANAGER_NAME
        manager_conds.append(Order.manager_name.ilike(_escape_like(branch), escape="\\"))  # perf-ok: ix_orders_manager_name_trgm
        manager_conds.append(_json_string_token_condition(Order.structured_data["parties"]["manager"]["name"], branch, dialect_name=dialect_name))
    if _is_admin_user(user):
        manager_conds.append(Order.partner_org_id.isnot(None))  # perf-ok: ix_orders_partner_org_id
    if u_id_str:
        user_id = int(u_id_str)
        sales_conds.append(_json_int_array_condition(Order.structured_data["assignments"]["sales_assignee_user_ids"], user_id))  # perf-ok: ix_orders_sd_sales_ids_trgm
        drawing_conds.append(_json_int_array_condition(Order.structured_data["assignments"]["drawing_assignee_user_ids"], user_id))  # perf-ok: ix_orders_sd_drawing_ids_trgm

    groups: dict[str, list[Any]] = {
        "sales": manager_conds + sales_conds,
        "construction": manager_conds + construction_conds,
        "drawing": drawing_conds,
        "all": manager_conds + sales_conds + drawing_conds + construction_conds,
    }
    selected_scope = (scope or resolve_mine_scope_for_user(user)).strip().lower()
    return groups.get(selected_scope, groups["all"])


def can_edit_erp(user: Any) -> bool:
    """Return whether the given user can edit ERP data.

    team 은 AUTH-01 정책 게이트와 **같은 정규화**(trim·upper·``MEASURE``→``SALES``)를
    거친다. 두 게이트가 갈라지면 team=``MEASURE`` 실측 담당자가 정책은 통과하고
    이 데코레이터에서만 403 을 맞는다.

    :param user: 대상 사용자(``role``·``team`` 속성).
    :return: ERP 수정 가능 여부.
    """
    if not user:
        return False
    if user.role == "ADMIN":
        return True
    return team_has_capability(getattr(user, "team", None), ERP_EDIT_ALLOWED_TEAMS)


def can_edit_construction_schedule(user: Any) -> bool:
    """시공일 · 시공시간을 정하거나 바꿀 수 있는가 — ERP 편집 팀(관리자 · CS · 영업) + 출고팀.

    출고팀은 시공일 두 칸만 쓴다(주문 폼 전체 저장은 :func:`can_edit_erp` 그대로). 설계서
    ``docs/specs/2026-11-04-shipment-partner-request-board_SPEC.md`` 결정 2. 협력사 계정은 안 된다.
    역할을 먼저 본다(ADMIN · STAFF · MANAGER 만) — :func:`can_edit_erp` 는 팀만 봐서 조회 전용(VIEWER) CS · 영업에도 참이다(F-01).

    :param user: 대상 사용자(``role``·``team`` 속성).
    :return: 시공 일정 쓰기 가능 여부.
    """
    if user is None or getattr(user, "partner_org_id", None) is not None or getattr(user, "is_active", True) is False:
        return False
    role = str(getattr(user, "role", "") or "").strip().upper()
    if role == "ADMIN":
        return True
    return role in ("STAFF", "MANAGER") and (can_edit_erp(user) or normalize_team(getattr(user, "team", None)) == "SHIPMENT")


def can_edit_shipment(user: Any) -> bool:
    """출고 배정 · 시공시간 · AS 넣기를 쓸 수 있는가 — 관리자 · CS팀 · 출고팀 STAFF · MANAGER 뿐(D31, 영업팀은 보기만).

    협력사 계정 · 비활성 · VIEWER · 시공팀 · 영업팀(``MEASURE`` 포함)은 안 된다. 정책 ``SHIPMENT_ASSIGN`` 의 문지기도 이 함수다.
    설계서 ``docs/specs/2026-11-09-tablet-production-ui_SPEC.md`` §14.4. 시공일 쓰기는 :func:`can_edit_construction_schedule`.
    """
    if user is None or getattr(user, "partner_org_id", None) is not None or getattr(user, "is_active", True) is False:
        return False
    role = str(getattr(user, "role", "") or "").strip().upper()
    if role == "ADMIN":
        return True
    return role in ("STAFF", "MANAGER") and team_has_capability(getattr(user, "team", None), ("CS", "SHIPMENT"))


def can_edit_erp_construction(user: Any) -> bool:
    """Return whether the user can edit construction-only ERP actions.

    :param user: 대상 사용자(``role``·``team`` 속성).
    :return: 시공 전용 ERP 액션 수정 가능 여부.
    """
    if not user:
        return False
    if user.role == "ADMIN":
        return True
    return normalize_team(getattr(user, "team", None)) == "CONSTRUCTION"


def can_act_construction(user: Any) -> bool:
    """시공 액션(시공 시작·완료·시공 불가)을 할 수 있는가 — 화면과 서버의 한 잣대.

    :func:`erp_construction_edit_required` 가 통과시키는 조건과 **같은 함수**를 쓴다.
    화면이 이 술어를 따로 흉내 내면(예: 시공팀만) CS·영업팀은 서버가 200 을 주는데도
    버튼이 하나도 없는 막다른 길을 보게 된다.

    :param user: 대상 사용자(``role``·``team`` 속성).
    :return: 시공 액션 가능 여부.
    """
    return can_edit_erp(user) or can_edit_erp_construction(user)


def erp_edit_required(f: Callable[..., Any]) -> Callable[..., Any]:
    """ERP Order write-permission decorator."""

    @wraps(f)
    def wrapped(*args: Any, **kwargs: Any) -> Any:
        user = get_user_by_id(session.get("user_id"))
        if not user:
            return jsonify({"success": False, "message": "로그인이 필요합니다."}), 401
        if not can_edit_erp(user):
            return jsonify({"success": False, "message": "ERP Order 수정 권한이 없습니다. (관리자, 라홈팀, 하우드팀, 영업팀만 수정 가능)"}), 403
        return f(*args, **kwargs)

    return wrapped


def shipment_edit_required(f: Callable[..., Any]) -> Callable[..., Any]:
    """출고 쓰기 데코레이터 — :func:`can_edit_shipment` 가 거짓이면 403(:func:`erp_edit_required` 와 같은 응답 꼴)."""

    @wraps(f)
    def wrapped(*args: Any, **kwargs: Any) -> Any:
        user = get_user_by_id(session.get("user_id"))
        if not user:
            return jsonify({"success": False, "message": "로그인이 필요합니다."}), 401
        if not can_edit_shipment(user):
            return jsonify({"success": False, "message": "출고 수정 권한이 없습니다. (관리자, CS팀, 출고팀만 수정 가능)"}), 403
        return f(*args, **kwargs)

    return wrapped


def erp_construction_edit_required(f: Callable[..., Any]) -> Callable[..., Any]:
    """Construction-only ERP write-permission decorator."""

    @wraps(f)
    def wrapped(*args: Any, **kwargs: Any) -> Any:
        user = get_user_by_id(session.get("user_id"))
        if not user:
            return jsonify({"success": False, "message": "로그인이 필요합니다."}), 401
        if can_act_construction(user):
            return f(*args, **kwargs)
        return jsonify({"success": False, "message": "시공 시작/완료 권한이 없습니다. (관리자, 라홈팀, 영업팀 또는 시공팀만 가능)"}), 403

    return wrapped


def can_view_order_amounts(user: Any) -> bool:
    """주문 금액(출고가·예약금·잔금·품목 금액·미수 합계)을 봐도 되는 사람인가 — **생산팀만 못 본다**(설계서 D7, 2026-11-09).

    협력사 계정은 생산팀이 아니라 여기서 가리지 않는다(협력사 범위는 따로 판정). ``user`` 가 None(내부 호출·시험)이면
    가리지 않는다 — 접근 자체는 ``login_required`` 가 막는다. 화면은 값을 비우지 않고 열·줄 자체를 뺀다(값도 안 보낸다).
    """
    if user is None:
        return True
    if getattr(user, "partner_org_id", None) is not None:
        return True
    return normalize_team(getattr(user, "team", None)) != "PRODUCTION"
