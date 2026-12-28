"""전화와 주소로 같은 고객의 열린 주문을 찾는다."""

from __future__ import annotations

import logging
from typing import Any, Optional

from foms.areas.order_lookup.queries.open_orders import (
    construction_dates,
    orders_by_address,
    orders_by_phone,
    read_open_orders,
)
from foms.areas.order_rules.service.policy_constants import STAGE_LABELS
from foms.areas.order_rules.service.sync_columns import is_placeholder_phone
from foms.services.phone_search import normalize_phone_digits, split_phone_pieces

logger = logging.getLogger("foms.services.orders.open_order_lookup")  # 운영 기록에 남는 이름을 옛것과 같게 둔다

#: 안내 한 줄에 보여 주는 주문 수(넘으면 "외 n건").
OPEN_ORDER_NOTICE_LIMIT = 3

#: 생성 기록(``ORDER_CREATED`` payload ``open_order_ids``)에 남기는 번호 수 상한.
OPEN_ORDER_RECORD_CAP = 20

#: 입력 전화에서 쓰는 번호 수(고객 칸에 번호를 둘까지 적는다).
_MAX_INPUT_PHONES = 2


def _input_phones(phone: Any) -> tuple[str, ...]:
    """입력 전화 → 견줄 번호들(자리표시자 · 겹침 빼고 둘까지).

    >>> _input_phones("010-1234-5678 / 010-9876-5432")
    ('01012345678', '01098765432')
    >>> _input_phones("010-0000-0000")
    ()
    >>> _input_phones("000-0000-0000")
    ()
    """
    pieces = split_phone_pieces(normalize_phone_digits(phone))
    real = [piece for piece in dict.fromkeys(pieces) if not _is_placeholder(piece)]
    return tuple(real[:_MAX_INPUT_PHONES])


def _is_placeholder(piece: str) -> bool:
    """실제 번호가 아닌가 — 전부 0 · 자릿수 모자람 · ``010-0000-0000`` 처럼 국번 뒤가 전부 0."""
    return is_placeholder_phone(piece) or set(piece[3:]) == {"0"}


def _matches(
    db: Any, *, phone: Any, address: Any, exclude_order_id: Optional[int], scope_clause: Any
) -> list[tuple[Any, str]]:
    """걸린 주문 ``(줄, 근거)`` — 전화로 걸린 것 먼저, 그다음 주소로만 걸린 것(각각 새 주문 먼저)."""
    base = read_open_orders(exclude_order_id, scope_clause)
    seen: dict[int, tuple[Any, str]] = {}
    for row in orders_by_phone(db, base, _input_phones(phone)):
        seen.setdefault(int(row.id), (row, "phone"))
    by_phone = sorted(seen.values(), key=lambda pair: -int(pair[0].id))
    by_address = [
        (row, "address") for row in orders_by_address(db, base, address) if int(row.id) not in seen
    ]
    return by_phone + by_address


def _stage_label(stage_code: Optional[str], status: Optional[str]) -> str:
    """단계 글(``생산`` · ``시공`` …). 단계 칸이 빈 옛 주문은 상태로, 옛 한글 값은 그대로."""
    return STAGE_LABELS.get(stage_code or "") or STAGE_LABELS.get(status or "") or (stage_code or "")


def find_open_orders_with_more(
    db: Any,
    *,
    phone: Any,
    name: Any = None,
    address: Any = None,
    exclude_order_id: Optional[int] = None,
    scope_clause: Any = None,
    limit: int = OPEN_ORDER_NOTICE_LIMIT,
) -> tuple[list[dict[str, Any]], int]:
    """같은 고객의 진행 중 주문 ``limit`` 건과, 그 밖에 더 걸린 건수("외 n건").

    Args:
        db: DB 세션.
        phone: 고객 전화(하이픈 · 번호 둘 붙임 허용). 자리표시자면 전화 축을 건너뛴다.
        name: 고객 이름. **찾는 데 쓰지 않는다**(이름만 같은 것은 치지 않는다 — M16).
        address: 고객 주소. 도로명 + 건물번호 + 호수가 있어야 주소 축이 돈다(적힌 시 · 구가 다른 집은 뺀다).
        exclude_order_id: 빼는 주문 번호(자기 자신 · 자기 초안 줄).
        scope_clause: 보는 사람 범위 SQL 조건(없으면 전체).
        limit: 돌려주는 건수.

    Returns:
        ``(주문 목록, 더 걸린 건수)``. 주문 한 줄은 ``order_id`` · ``stage_code`` · ``stage_label`` ·
        ``construction_dates`` · ``address`` · ``customer_name`` · ``reason``(``phone`` | ``address``).
    """
    matches = _matches(
        db, phone=phone, address=address, exclude_order_id=exclude_order_id, scope_clause=scope_clause
    )
    shown = matches[: max(0, int(limit))]
    dates = construction_dates(db, [int(row.id) for row, _ in shown])
    orders = [
        {
            "order_id": int(row.id),
            "stage_code": row.erp_stage_code,
            "stage_label": _stage_label(row.erp_stage_code, row.status),
            "construction_dates": dates.get(int(row.id), []),
            "address": row.address or "",
            "customer_name": row.customer_name or "",
            "reason": reason,
        }
        for row, reason in shown
    ]
    return orders, len(matches) - len(shown)


def find_open_orders_for_customer(
    db: Any,
    *,
    phone: Any,
    name: Any = None,
    address: Any = None,
    exclude_order_id: Optional[int] = None,
    scope_clause: Any = None,
    limit: int = OPEN_ORDER_NOTICE_LIMIT,
) -> list[dict[str, Any]]:
    """같은 고객의 진행 중 주문(휴지통 · 초안 · 완료 단계 · 자기 자신 제외). 없으면 빈 목록.

    인자 · 돌려주는 줄은 :func:`find_open_orders_with_more` 와 같다.
    """
    orders, _more = find_open_orders_with_more(
        db,
        phone=phone,
        name=name,
        address=address,
        exclude_order_id=exclude_order_id,
        scope_clause=scope_clause,
        limit=limit,
    )
    return orders


def created_event_payload(db: Any, order: Any, payload: dict[str, Any]) -> dict[str, Any]:
    """``ORDER_CREATED`` 기록에 그때 같은 고객의 진행 중 주문 번호(``open_order_ids``)를 더한다.

    "진행 중 주문이 있는데도 새로 만든 주문" 수를 이 값으로 센다. 화면 없이 들어오는 주문(채널톡 · 협력사 ·
    옛 폼 · 네이버)도 똑같이 남긴다. 찾기가 실패해도 주문 만들기는 막지 않고, 그때는 열쇠를 넣지 않아
    "없었다"(빈 목록)와 "못 셌다"(열쇠 없음)를 가른다.

    찾기는 연결의 저장점 안에서 돈다. PostgreSQL 은 SQL 오류 하나로 트랜잭션 전체가 깨지므로 그 저장점만
    되돌리고 이어 간다. ``Session.begin_nested()`` 는 저장점을 열기 전에 flush 하므로 쓰지 않는다
    (초안을 정식 주문으로 바꾸는 길은 바꾼 칸을 아직 flush 하지 않은 채 여기를 부른다).

    Args:
        db: 주문을 만드는 세션. 자동 flush 없이 읽어, 만드는 중인 줄을 중간에 밀어 넣지 않는다.
        order: 방금 만든 주문. ``phone`` · ``address`` · ``id`` 를 읽는다.
        payload: 원래 기록 내용.

    Returns:
        ``open_order_ids`` 가 더해진 새 dict.
    """
    out = dict(payload)
    savepoint = None
    try:
        savepoint = db.connection().begin_nested()
        with db.no_autoflush:
            matches = _matches(
                db,
                phone=getattr(order, "phone", None),
                address=getattr(order, "address", None),
                exclude_order_id=getattr(order, "id", None),
                scope_clause=None,
            )
        savepoint.commit()
        out["open_order_ids"] = [int(row.id) for row, _ in matches[:OPEN_ORDER_RECORD_CAP]]
    except Exception:
        if savepoint is not None and savepoint.is_active:
            savepoint.rollback()
        logger.warning(
            "open_order_ids 기록을 건너뜀 order_id=%s", getattr(order, "id", None), exc_info=True
        )
    return out
