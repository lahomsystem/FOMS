"""주문을 볼 수 있는지, 고칠 수 있는지 가린다."""

from __future__ import annotations

import json
import re
from functools import wraps
from typing import Any, Callable

from flask import jsonify, session
from sqlalchemy import String, cast, or_, select, union
from sqlalchemy.sql.util import ClauseAdapter

from db import db_session
from foms.core.access import get_user_by_id
from foms.core.scope.freelancer_lists import freelancer_mine_sql_filter, freelancer_order_related, is_list_freelancer
from foms.persistence.main.models import Order
from foms.services.erp_search_text_column import adaptable_scope_conds
from foms.services.orders.manager_names import order_manager_match_names
from foms.services.orders.order_mutation_policy import normalize_team, team_has_capability

ERP_EDIT_ALLOWED_TEAMS = ("CS", "SALES")

_MINE_SCOPE_BY_TEAM = {
    "DRAWING": "drawing",
    "SALES": "sales",
    "MEASURE": "sales",
    "CS": "sales",
    "ACCOUNTING": "sales",
    "CONSTRUCTION": "construction",
}

#: LIKE 가 특별하게 읽는 글자. 앞에 역슬래시를 붙여 글자 그대로 찾게 한다.
_LIKE_ESCAPE_RE = re.compile(r"([%_\\])")

#: '내 것' 을 찾을 때 이름을 보는 칸. 문서 전체를 뒤지면 거의 모든 주문에 있는 이름에서 아주 느려지므로 칸마다 본다.
_MANAGER_PATHS = (("parties", "manager", "name"), ("parties", "manager", "names"), ("workflow", "current_quest", "owner_person"))
_INSTALLER_PATHS = (("shipment", "construction_workers"), ("shipment", "main_installers"))
#: 옛 주문은 도면 담당이 문서 맨 위에 있다.
_DRAFTER_PATHS = (("assignments", "drawing_assignees"), ("drawing_assignees",))

__all__ = [
    "build_mine_sql_filter",
    "mine_membership_clause",
    "can_act_construction",
    "can_edit_erp",
    "can_edit_erp_construction",
    "erp_edit_required",
    "erp_construction_edit_required",
    "can_edit_shipment",
    "shipment_edit_required",
]


def _escape_like(value: str) -> str:
    """LIKE 가 특별하게 읽는 글자를 글자 그대로 찾게 바꾼다."""
    return _LIKE_ESCAPE_RE.sub(r"\\\1", value)


def _current_dialect_name() -> str:
    """지금 쓰는 DB 의 종류(``postgresql`` · ``sqlite``). 알 수 없으면 빈 글이다."""
    try:
        bind = db_session.get_bind()
        return getattr(getattr(bind, "dialect", None), "name", "") or ""
    except Exception:  # noqa: BLE001 — 종류를 몰라도 조건은 만들 수 있으니 화면을 막지 않는다.
        return ""


def _json_string_token_condition(expr: Any, value: str, *, dialect_name: str) -> Any:
    """JSON 칸에 ``value`` 가 글 하나로 통째로 들어 있는지 본다. SQLite 는 한글을 풀어 쓴 꼴로도 찾는다."""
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
    """숫자 목록 칸에 ``value`` 가 들어 있는지 본다. 1 을 찾을 때 10 이 걸리지 않게 앞뒤 글자까지 맞춘다."""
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
    """그 사람의 팀이 어느 담당 칸으로 '내 것'을 가리는지 돌려준다. 관리자와 나머지 팀은 ``all`` 이다."""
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


#: 관리자가 직접 처리하는 지사의 담당 이름. 관리자가 '내 것만' 을 켜면 본인 담당과 함께 보인다.
#: 도면 알림의 ``ADMIN_HANDLED_MANAGER_KEYWORD`` 와 같아야 한다.
ADMIN_EXTRA_MINE_MANAGER_NAME = "양산지사"


def _is_admin_user(user: Any) -> bool:
    return str(getattr(user, "role", "") or "").strip().upper() == "ADMIN"


def _user_number(user: Any) -> int | None:
    try:
        return int(getattr(user, "id", None))
    except (TypeError, ValueError):
        return None


def _dict_or_empty(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _is_manager(user: Any, order: Any, doc: dict[str, Any]) -> bool:
    """주문 담당자인지 본다. 대표가 아닌 담당자도 담당자다.

    관리자는 지사 주문과 협력사 주문도 맡은 것으로 본다. 협력사 주문은 담당이 협력사 직원이라
    우리 직원 누구의 '내 할 일'에도 걸리지 않는다.
    """
    manager = _dict_or_empty(_dict_or_empty(doc.get("parties")).get("manager"))
    quest = _dict_or_empty(_dict_or_empty(doc.get("workflow")).get("current_quest"))
    names = {
        str(name or "").strip().lower()
        for name in (getattr(order, "manager_name", None), manager.get("name"), quest.get("owner_person"))
    }
    names.update(order_manager_match_names(doc))
    names.discard("")
    if _normalized_identity_values(user) & names:
        return True
    return _is_admin_user(user) and (
        ADMIN_EXTRA_MINE_MANAGER_NAME.lower() in names or getattr(order, "partner_org_id", None) is not None
    )


def _is_drafter(user: Any, user_id: int | None, doc: dict[str, Any]) -> bool:
    """도면 담당인지 본다. 담당은 배정 칸에 있고, 옛 주문은 문서 맨 위에도 있다."""
    assignments = _dict_or_empty(doc.get("assignments"))
    ids = _normalized_int_values(assignments.get("drawing_assignee_user_ids"))
    names: set[str] = set()
    for people in (assignments.get("drawing_assignees"), doc.get("drawing_assignees")):
        ids |= _assignment_ids(people)
        names |= _assignment_names(people)
    return bool(_normalized_identity_values(user) & names) or user_id in ids


def _is_installer(user: Any, doc: dict[str, Any]) -> bool:
    """시공자인지 본다. 본 시공자도 시공자다."""
    shipment = _dict_or_empty(doc.get("shipment"))
    names = _assignment_names(shipment.get("construction_workers")) | _assignment_names(shipment.get("main_installers"))
    return bool(_normalized_identity_values(user) & names)


def is_order_related_to_user(order: Any, user: Any, *, scope: str | None = None) -> bool:
    """그 사람이 맡은 주문인지 가린다.

    프리랜서는 연결 표만 본다. 이름이나 담당 번호로 가리면 이름이 같은 남의 주문이 끼고,
    담당에서 빠진 뒤에도 그 주문이 계속 보인다.

    Args:
        scope: 어느 담당으로 볼지(``sales`` · ``drawing`` · ``construction`` · ``all``). 생략하면 그 사람의 팀을 따른다.
    """
    if not order or not user:
        return False
    if is_list_freelancer(user):
        return freelancer_order_related(user, order)
    user_id = _user_number(user)
    if user_id is None and not _normalized_identity_values(user):
        return False

    doc = _dict_or_empty(getattr(order, "structured_data", None))
    manager = _is_manager(user, order, doc)
    sales_ids = _normalized_int_values(_dict_or_empty(doc.get("assignments")).get("sales_assignee_user_ids"))
    matches = {
        "sales": manager or user_id in sales_ids,
        "drawing": _is_drafter(user, user_id, doc),
        "construction": manager or _is_installer(user, doc),
    }
    selected_scope = (scope or resolve_mine_scope_for_user(user)).strip().lower()
    return matches.get(selected_scope, any(matches.values()))


def mine_membership_clause(conds: list[Any], scope_conds: list[Any] | None = None) -> Any | None:
    """``build_mine_sql_filter`` 의 조건 목록을 "이 번호들 가운데 하나" 라는 조건 하나로 묶는다.

    ``or_(*conds)`` 로 묶으면 DB 가 색인을 쓰지 못하고 주문마다 문서를 여러 번 푼다. 그래서 조건마다 주문 번호를
    따로 뽑아 합친다. 고르는 주문은 ``or_(*conds)`` 와 같다.

    Args:
        conds: 묶을 조건. 비어 있으면 None 을 돌려준다. 그때 모두 보일지 하나도 안 보일지는 부르는 쪽이 정한다.
        scope_conds: 바깥에서 이미 건 조건. 번호를 뽑을 때도 함께 걸어 덜 읽게 한다.
    """
    if not conds:
        return None
    mine = Order.__table__.alias("orders_mine")
    adapter = ClauseAdapter(mine)
    scope = [adapter.traverse(cond) for cond in adaptable_scope_conds(scope_conds or [])]
    return Order.id.in_(union(*(select(mine.c.id).where(*scope, adapter.traverse(cond)) for cond in conds)))


def _json_column(path: tuple[str, ...]) -> Any:
    column = Order.structured_data
    for key in path:
        column = column[key]
    return column


def _names_at(paths: tuple[tuple[str, ...], ...], names: list[str], dialect_name: str) -> list[Any]:
    """``names`` 가운데 하나가 ``paths`` 의 칸에 있는지 보는 조건들."""
    return [
        _json_string_token_condition(_json_column(path), name, dialect_name=dialect_name)
        for name in names
        for path in paths
    ]


def _manager_name_is(name: str) -> Any:
    return Order.manager_name.ilike(_escape_like(name), escape="\\")  # perf-ok: ix_orders_manager_name_trgm


def _manager_conds(user: Any, names: list[str], dialect_name: str) -> list[Any]:
    """주문 담당자로 찾는 조건들. :func:`_is_manager` 와 같은 주문을 골라야 한다."""
    conds: list[Any] = []
    for name in names:
        conds += [_manager_name_is(name), *_names_at(_MANAGER_PATHS, [name], dialect_name)]
    if not _is_admin_user(user):
        return conds
    branch = ADMIN_EXTRA_MINE_MANAGER_NAME
    if branch not in names:
        conds += [_manager_name_is(branch), *_names_at(_MANAGER_PATHS[:1], [branch], dialect_name)]
    return [*conds, Order.partner_org_id.isnot(None)]  # perf-ok: ix_orders_partner_org_id


def build_mine_sql_filter(user: Any, scope: str | None = None) -> list[Any]:
    """'내 것' 을 고르는 SQL 조건 목록을 만든다. 하나라도 맞으면 내 주문이다.

    프리랜서는 ``scope`` 와 상관없이 연결 표만 본다. 영업과 시공은 담당자가 주문의 담당자 칸에 적히므로 그 칸도 본다.
    시공자 칸에는 바깥 기사가 적히기도 해서 그 칸만 보면 내 주문이 빠진다. 도면 담당은 대개 주문 담당자와 다른
    사람이라 담당자 칸을 보지 않는다.

    Args:
        scope: 어느 담당으로 볼지(``sales`` · ``drawing`` · ``construction`` · ``all``). 생략하면 그 사람의 팀을 따른다.
    """
    if is_list_freelancer(user):
        return freelancer_mine_sql_filter(user)
    dialect_name = _current_dialect_name()
    names = [name for name in dict.fromkeys(((user.name or "").strip(), (user.username or "").strip())) if name]

    managers = _manager_conds(user, names, dialect_name)
    sales: list[Any] = []
    drafters = _names_at(_DRAFTER_PATHS, names, dialect_name)
    installers = _names_at(_INSTALLER_PATHS, names, dialect_name)
    if getattr(user, "id", None):
        user_id = int(str(user.id))
        assignments = Order.structured_data["assignments"]
        sales.append(_json_int_array_condition(assignments["sales_assignee_user_ids"], user_id))  # perf-ok: ix_orders_sd_sales_ids_trgm
        drafters.append(_json_int_array_condition(assignments["drawing_assignee_user_ids"], user_id))  # perf-ok: ix_orders_sd_drawing_ids_trgm

    groups = {"sales": managers + sales, "construction": managers + installers, "drawing": drafters}
    selected_scope = (scope or resolve_mine_scope_for_user(user)).strip().lower()
    return groups.get(selected_scope, managers + sales + drafters + installers)


def can_edit_erp(user: Any) -> bool:
    """주문을 고칠 수 있는 사람인지 가린다. 관리자와 CS팀 · 영업팀이다.

    팀 이름은 주문 저장을 막는 정책과 같은 규칙으로 맞춘다. 다르게 맞추면 한쪽은 열어 주고 한쪽은 막는다.
    """
    if not user:
        return False
    if user.role == "ADMIN":
        return True
    return team_has_capability(getattr(user, "team", None), ERP_EDIT_ALLOWED_TEAMS)


def _may_write(user: Any, team_may: Callable[[Any], bool]) -> bool:
    """켜져 있는 우리 직원 가운데 관리자이거나, 직원 · 매니저이면서 ``team_may`` 에 드는 사람인지 가린다."""
    if user is None or getattr(user, "partner_org_id", None) is not None or getattr(user, "is_active", True) is False:
        return False
    role = str(getattr(user, "role", "") or "").strip().upper()
    if role == "ADMIN":
        return True
    return role in ("STAFF", "MANAGER") and team_may(user)


def can_edit_construction_schedule(user: Any) -> bool:
    """시공일과 시공 시간을 정하거나 바꿀 수 있는 사람인지 가린다. 관리자와 CS팀 · 영업팀 · 출고팀이다.

    출고팀은 이 두 칸만 고치고, 주문의 나머지는 :func:`can_edit_erp` 를 따른다. 그 함수는 팀만 보므로
    보기만 하는 사람과 협력사 계정은 여기서 먼저 막는다.
    """
    return _may_write(user, lambda who: can_edit_erp(who) or normalize_team(getattr(who, "team", None)) == "SHIPMENT")


def can_edit_shipment(user: Any) -> bool:
    """출고 배정 · 시공 시간 · AS 넣기를 쓸 수 있는 사람인지 가린다. 관리자와 CS팀 · 출고팀이고, 영업팀은 보기만 한다.

    정책 ``SHIPMENT_ASSIGN`` 도 이 함수로 가린다. 시공일은 :func:`can_edit_construction_schedule` 이 가린다.
    """
    return _may_write(user, lambda who: team_has_capability(getattr(who, "team", None), ("CS", "SHIPMENT")))


def can_edit_erp_construction(user: Any) -> bool:
    """시공 화면에서만 하는 일을 할 수 있는 사람인지 가린다. 관리자와 시공팀이다."""
    if not user:
        return False
    if user.role == "ADMIN":
        return True
    return normalize_team(getattr(user, "team", None)) == "CONSTRUCTION"


def can_act_construction(user: Any) -> bool:
    """시공 시작 · 완료 · 시공 불가를 누를 수 있는 사람인지 가린다.

    :func:`erp_construction_edit_required` 와 화면이 함께 쓴다. 화면이 따로 가리면 서버는 받아 주는데 단추가 없는
    사람이 생긴다.
    """
    return can_edit_erp(user) or can_edit_erp_construction(user)


def _only_if(may: Callable[[Any], bool], refusal: str, view: Callable[..., Any]) -> Callable[..., Any]:
    """로그인하지 않았으면 401, ``may`` 가 거짓이면 403 과 ``refusal`` 을 준다."""

    @wraps(view)
    def guarded(*args: Any, **kwargs: Any) -> Any:
        user = get_user_by_id(session.get("user_id"))
        if not user:
            return jsonify({"success": False, "message": "로그인이 필요합니다."}), 401
        if not may(user):
            return jsonify({"success": False, "message": refusal}), 403
        return view(*args, **kwargs)

    return guarded


def erp_edit_required(f: Callable[..., Any]) -> Callable[..., Any]:
    """:func:`can_edit_erp` 인 사람만 들여보낸다."""
    return _only_if(can_edit_erp, "ERP Order 수정 권한이 없습니다. (관리자, 라홈팀, 하우드팀, 영업팀만 수정 가능)", f)


def shipment_edit_required(f: Callable[..., Any]) -> Callable[..., Any]:
    """:func:`can_edit_shipment` 인 사람만 들여보낸다."""
    return _only_if(can_edit_shipment, "출고 수정 권한이 없습니다. (관리자, CS팀, 출고팀만 수정 가능)", f)


def erp_construction_edit_required(f: Callable[..., Any]) -> Callable[..., Any]:
    """:func:`can_act_construction` 인 사람만 들여보낸다."""
    return _only_if(can_act_construction, "시공 시작/완료 권한이 없습니다. (관리자, 라홈팀, 영업팀 또는 시공팀만 가능)", f)


def can_view_order_amounts(user: Any) -> bool:
    """주문 금액(출고가 · 예약금 · 잔금 · 품목 금액 · 미수 합계)을 봐도 되는 사람인지 가린다. 생산팀만 못 본다.

    협력사 계정은 볼 수 있는 주문을 따로 가리므로 여기서 막지 않는다. ``user`` 가 None 이면 막지 않는다.
    로그인하지 않은 사람은 ``login_required`` 가 막는다. 화면은 값만 비우지 말고 칸을 통째로 뺀다.
    """
    if user is None:
        return True
    if getattr(user, "partner_org_id", None) is not None:
        return True
    return normalize_team(getattr(user, "team", None)) != "PRODUCTION"
