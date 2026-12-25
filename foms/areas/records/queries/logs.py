"""보안 로그와 파일 열람 기록을 DB 에서 읽는다."""

from __future__ import annotations

from typing import Any

from sqlalchemy import or_
from sqlalchemy.orm import Query, Session, scoped_session

from foms.services.audit_message_display import collect_order_ids
from models import AccessLog, Order, SecurityLog, User

__all__ = [
    "FILE_ACCESS_ACTIONS",
    "PER_PAGE",
    "RECENT_ROWS",
    "Db",
    "access_logs",
    "customer_names_of",
    "every_user",
    "page_of",
    "recent_actions",
    "security_logs",
]

Db = Session | scoped_session

#: 한 쪽에 보이는 줄 수.
PER_PAGE = 50

#: 파일을 연 기록의 종류. 기록하는 쪽(``foms.services.audit_writer.record_file_access``)이 이 셋만 쓴다.
FILE_ACCESS_ACTIONS = ("FILE_VIEW", "FILE_PRESIGNED", "FILE_DOWNLOAD")

# 권한이 없어 막힌 기록. 예전 기록은 행위 코드 없이 글로만 남아 있어 두 가지를 함께 본다.
# 양이 많아 섞어 두면 첫 쪽이 이것으로 덮인다. 그래서 처음에는 빼고, 켜면 보여 준다.
_DENIED_ACTIONS = ("ACCESS_DENIED", "CSRF_BLOCKED")
_DENIED_MESSAGE_PREFIX = "권한 없는 접근 시도"

#: 칸에 띄울 후보를 뽑으려고 훑는 최근 기록 수. 전체를 훑으면 기록이 쌓일수록 화면이 느려진다.
RECENT_ROWS = 5000


def security_logs(db: Db, filters: dict[str, Any]) -> Query:
    """조건에 맞는 보안 로그. 새 것부터 늘어놓는다."""
    newest_first = db.query(SecurityLog).order_by(SecurityLog.timestamp.desc(), SecurityLog.id.desc())
    return _filter_security_logs(newest_first, filters)


def access_logs(db: Db, filters: dict[str, Any]) -> Query:
    """조건에 맞는 파일 열람 기록. 새 것부터 늘어놓는다."""
    newest_first = db.query(AccessLog).order_by(AccessLog.timestamp.desc(), AccessLog.id.desc())
    return _filter_access_logs(newest_first, filters)


def page_of(query: Query, page: int) -> dict[str, Any]:
    """한 쪽에 보일 기록과 쪽 수를 센다. 기록이 없어도 쪽 수는 1 이다."""
    total = query.count()
    logs = query.offset((page - 1) * PER_PAGE).limit(PER_PAGE).all()
    return {
        "logs": logs,
        "page": page,
        "total_pages": max((total + PER_PAGE - 1) // PER_PAGE, 1),
        "total_logs": total,
    }


def recent_actions(db: Db) -> list[str]:
    """행위 칸에 후보로 띄울 최근 행위 코드."""
    rows = (
        db.query(SecurityLog.action)
        .filter(SecurityLog.action.isnot(None))
        .order_by(SecurityLog.id.desc())
        .limit(RECENT_ROWS)
        .all()
    )
    return sorted({row[0] for row in rows})


def every_user(db: Db) -> list[User]:
    """사람을 고르는 칸과 이름 표시에 쓸 모든 계정. 이름 차례다."""
    return db.query(User).order_by(User.name, User.username).all()


def customer_names_of(db: Db, logs: list[SecurityLog]) -> dict[int, str]:
    """이 쪽의 기록이 말하는 주문들의 고객 이름을 한 번에 읽는다. 없는 주문은 담지 않는다."""
    order_ids = set(collect_order_ids(entry.message for entry in logs))
    # 대상이 따로 적힌 기록은 글에 주문 번호가 없을 수 있다.
    order_ids.update(
        entry.target_id for entry in logs
        if entry.target_type == "order" and entry.target_id
    )
    if not order_ids:
        return {}
    rows = (
        db.query(Order.id, Order.customer_name)
        .filter(Order.id.in_(order_ids))
        .all()  # perf-ok: bounded by page size, single batched lookup
    )
    return {row[0]: row[1] for row in rows if row[1]}


def _filter_security_logs(query: Query, filters: dict[str, Any]) -> Query:
    query = _in_period(query, SecurityLog.timestamp, filters)
    # 행위를 콕 집어 찾을 때는 막힌 기록도 찾을 수 있어야 한다.
    if not filters["include_denied"] and not filters["action"]:
        query = _without_denied(query)
    query = _equal_to(query, SecurityLog, filters, ("user_id", "action", "target_type", "target_id"))
    return _with_word(query, filters["search"]) if filters["search"] else query


def _filter_access_logs(query: Query, filters: dict[str, Any]) -> Query:
    """파일 열람 기록을 거른다.

    표에는 파일을 연 기록 말고도 고객 이름과 연락처가 글로 담긴 예전 기록이 섞여 있다.
    화면 이름과 상관없는 개인정보가 보이지 않게, ``include_legacy`` 를 켤 때만 그것까지 보여 준다.
    """
    if not filters["include_legacy"]:
        query = query.filter(AccessLog.action.in_(FILE_ACCESS_ACTIONS))
    query = _equal_to(query, AccessLog, filters, ("user_id", "action"))
    query = _in_period(query, AccessLog.timestamp, filters)
    if filters["order_id"]:
        query = query.filter(AccessLog.detail["order_id"].as_integer() == filters["order_id"])
    if filters["storage_key"]:
        pattern = f"%{filters['storage_key']}%"
        query = query.filter(AccessLog.additional_data.ilike(pattern))  # perf-ok: bounded admin audit cold path
    return query


def _equal_to(query: Query, model: type, filters: dict[str, Any], names: tuple[str, ...]) -> Query:
    """값이 적힌 조건만 골라 똑같은 것을 찾는다."""
    for name in names:
        if filters[name]:
            query = query.filter(getattr(model, name) == filters[name])
    return query


def _in_period(query: Query, timestamp: Any, filters: dict[str, Any]) -> Query:
    if filters["timestamp_from"] is not None:
        query = query.filter(timestamp >= filters["timestamp_from"])
    if filters["timestamp_to"] is not None:
        query = query.filter(timestamp < filters["timestamp_to"])
    return query


def _without_denied(query: Query) -> Query:
    return query.filter(
        or_(SecurityLog.action.is_(None), SecurityLog.action.notin_(_DENIED_ACTIONS)),
        or_(SecurityLog.message.is_(None), SecurityLog.message.notlike(f"{_DENIED_MESSAGE_PREFIX}%")),
    )


def _with_word(query: Query, word: str) -> Query:
    """글이나 행위자 이름에 ``word`` 가 든 기록을 찾는다."""
    pattern = f"%{word}%"
    return query.join(User, User.id == SecurityLog.user_id, isouter=True).filter(
        or_(
            User.name.ilike(pattern),  # perf-ok: bounded admin audit search cold path
            SecurityLog.message.ilike(pattern),  # perf-ok: bounded admin audit search cold path
        )
    )
