"""이 사람이 이 주문의 첨부를 보고 · 고치고 · 지우고 · 차례를 바꿔도 되는지 가린다."""

from __future__ import annotations

from typing import Any

from sqlalchemy import func, or_

from foms.core.db import get_db
from foms.services.erp_display import _can_modify_sales_domain
from foms.services.erp_permissions import is_order_related_to_user
from foms.services.orders.manager_names import order_manager_match_names
from foms.services.orders.order_mutation_policy import normalize_team, team_has_capability
from models import User

__all__ = [
    "can_delete_order_attachment",
    "can_manage_order_attachments",
    "can_modify_order_attachment",
    "can_reorder_order_attachments",
    "is_partner_original_key",
    "user_may_reorder_attachments",
]

#: 관리자처럼 첨부 차례를 바꿀 수 있는 역할과 팀. 지우기와 품목 잇기는 이 표를 쓰지 않는다.
_REORDER_LIKE_ADMIN_ROLES = frozenset({"ADMIN", "MANAGER"})
_REORDER_LIKE_ADMIN_TEAMS = frozenset({"CS"})


def _structured_data(order: Any) -> dict[str, Any]:
    raw = getattr(order, "structured_data", None)
    return raw if isinstance(raw, dict) else {}


def _collect_sales_manager_tokens(order: Any, sd: dict[str, Any]) -> set[str]:
    """주문에 적힌 담당자의 이름과 번호를 소문자로 모은다."""
    parties = sd.get("parties") if isinstance(sd.get("parties"), dict) else {}
    manager = parties.get("manager") if isinstance(parties.get("manager"), dict) else {}
    workflow = sd.get("workflow") if isinstance(sd.get("workflow"), dict) else {}
    current_quest = (
        workflow.get("current_quest")
        if isinstance(workflow.get("current_quest"), dict)
        else {}
    )
    tokens: set[str] = set()
    for raw in (
        getattr(order, "manager_name", None),
        manager.get("name"),
        manager.get("user_id"),
        manager.get("id"),
        current_quest.get("owner_person"),
    ):
        value = str(raw or "").strip().lower()
        if value:
            tokens.add(value)
    tokens.update(order_manager_match_names(sd))
    return tokens


def _manager_id_token_matches(user: Any, order: Any, sd: dict[str, Any]) -> bool:
    """담당자 칸에 이 사람의 번호가 적혀 있는지."""
    try:
        current_user_id = int(getattr(user, "id", None))
    except (TypeError, ValueError):
        return False
    for token in _collect_sales_manager_tokens(order, sd):
        if token.isdigit() and int(token) == current_user_id:
            return True
    return False


def _manager_name_db_lookup_matches(user: Any, order: Any, sd: dict[str, Any]) -> bool:
    """담당자를 번호로 정해 두지 않은 주문에서, 담당자 이름이 이 사람의 이름이나 아이디와 같은지."""
    assignments = sd.get("assignments") if isinstance(sd.get("assignments"), dict) else {}
    if assignments.get("sales_assignee_user_ids"):
        return False

    try:
        current_user_id = int(getattr(user, "id", None))
    except (TypeError, ValueError):
        return False

    name_tokens = {token for token in _collect_sales_manager_tokens(order, sd) if token and not token.isdigit()}
    if not name_tokens:
        return False

    db = get_db()
    matched_ids = {
        row[0]
        for row in db.query(User.id)
        .filter(
            or_(
                func.lower(User.name).in_(name_tokens),
                func.lower(User.username).in_(name_tokens),
            )
        )
        .all()
    }
    return current_user_id in matched_ids


def can_manage_order_attachments(user: Any, order: Any) -> bool:
    """이 주문의 첨부를 모두 다룰 수 있는지. 관리자와 주문 담당자가 된다."""
    if not user or not order:
        return False
    if getattr(user, "role", None) == "ADMIN":
        return True

    sd = _structured_data(order)
    if is_order_related_to_user(order, user, scope="sales"):
        return True

    if _can_modify_sales_domain(user, order, sd):
        return True
    if _manager_id_token_matches(user, order, sd):
        return True
    return _manager_name_db_lookup_matches(user, order, sd)


#: 협력사가 올린 파일이 들어가는 폴더. 이 폴더의 파일은 원본으로 남겨 둔다.
PARTNER_ORIGINAL_FOLDERS = ("partner_draft", "partner_measurement")


def is_partner_original_key(storage_key: Any) -> bool:
    """협력사가 올린 원본 파일인지."""
    parts = str(storage_key or "").split("/")
    return len(parts) >= 3 and parts[0] == "orders" and parts[2] in PARTNER_ORIGINAL_FOLDERS


def _is_drawing_team_drawing_cleanup(user: Any, attachment: Any) -> bool:
    """도면팀이 도면 칸의 파일을 정리하는 경우인지. 지금 전달된 최종 도면은 지우는 쪽에서 따로 막는다."""
    if (getattr(user, "role", None) or "").strip().upper() == "VIEWER":
        return False
    if normalize_team(getattr(user, "team", None)) != "DRAWING":
        return False
    return str(getattr(attachment, "category", "") or "").strip().lower() == "drawing"


def _can_delete_by_owner_rule(user: Any, order: Any, attachment: Any) -> bool:
    """관리자 · 주문 담당자 · 올린 본인인지."""
    if can_manage_order_attachments(user, order):
        return True

    try:
        current_user_id = int(getattr(user, "id", None))
    except (TypeError, ValueError):
        current_user_id = None

    attachment_user_id = getattr(attachment, "user_id", None)
    return (
        current_user_id is not None
        and attachment_user_id is not None
        and attachment_user_id == current_user_id
    )


def _is_partner_original_guarded(user: Any, attachment: Any) -> bool | None:
    """협력사 원본이면 관리자인지를, 아니면 None 을 돌려준다."""
    # 협력사가 낸 초안 도면과 실측 사진은 실측 책임을 가리는 근거라 관리자만 지운다.
    if is_partner_original_key(getattr(attachment, "storage_key", None)):
        return (getattr(user, "role", None) or "").strip().upper() == "ADMIN"
    return None


def can_delete_order_attachment(user: Any, order: Any, attachment: Any) -> bool:
    """이 첨부를 지우거나 되살릴 수 있는지."""
    if not user or not order or not attachment:
        return False
    partner = _is_partner_original_guarded(user, attachment)
    if partner is not None:
        return partner
    if _is_drawing_team_drawing_cleanup(user, attachment):
        return True
    return _can_delete_by_owner_rule(user, order, attachment)


def can_modify_order_attachment(user: Any, order: Any, attachment: Any) -> bool:
    """이 첨부의 품목이나 종류를 고칠 수 있는지. 도면팀의 도면 칸 정리 규칙은 여기에 쓰지 않는다."""
    if not user or not order or not attachment:
        return False
    partner = _is_partner_original_guarded(user, attachment)
    if partner is not None:
        return partner
    return _can_delete_by_owner_rule(user, order, attachment)


def can_reorder_order_attachments(user: Any, order: Any) -> bool:
    """이 주문의 첨부 차례를 바꿀 수 있는지. 관리자 · 매니저 · CS 팀 · 주문 담당자가 된다."""
    if not user or not order:
        return False
    role = (getattr(user, "role", None) or "").strip().upper()
    if role == "VIEWER":
        return False
    if role in _REORDER_LIKE_ADMIN_ROLES:
        return True
    if team_has_capability(getattr(user, "team", None), _REORDER_LIKE_ADMIN_TEAMS):
        return True
    return can_manage_order_attachments(user, order)


def user_may_reorder_attachments(user: Any, order: Any, attachments: Any) -> bool:
    """받은 첨부의 차례를 저장할 수 있는지. 차례를 바꿀 수 있는 사람이 아니면 첨부를 모두 고칠 수 있어야 한다."""
    if can_reorder_order_attachments(user, order):
        return True
    live = list(attachments or ())
    if not live:
        return False
    return all(can_modify_order_attachment(user, order, att) for att in live)
