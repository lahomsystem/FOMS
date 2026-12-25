"""정산 동기화의 상태 · 실행 기록 · 받아 온 줄을 읽고 쓴다."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Optional, Sequence

from sqlalchemy import func, update
from sqlalchemy.orm import Session

from foms.areas.naver.schemas.settle_fields import PARTITION_TOTAL_ATTR, SETTING_KEY, MATCH_CHUNK, q
from foms.core.settings import saved_setting, write_setting
from foms.services.datetime_kst import now_utc_naive
from models import ExternalOrderLink, NaverSettleSyncRun


def read_settle_state(session: Session) -> dict[str, Any]:
    """저장된 정산 동기화 상태를 준다. 없거나 dict 가 아니면 빈 dict.

    Args:
        session: DB 세션.

    Returns:
        상태 dict(``coverage_from``·``coverage_to``·``vat_final_month`` 등).
    """
    value = saved_setting(session, SETTING_KEY).value
    return value if isinstance(value, dict) else {}


def write_settle_state(session: Session, state: dict[str, Any]) -> None:
    """동기화 상태를 적는다. 줄이 없으면 만든다. commit 은 부르는 쪽이 한다.

    Args:
        session: DB 세션.
        state: 통째로 저장할 상태 dict.
    """
    write_setting(session, SETTING_KEY, state)


def write_run_progress(session: Session, run_id: int, progress: dict[str, Any]) -> None:
    """실행 기록 줄에 지금까지의 진행을 적는다. 일하는 세션이 아니라 따로 연 연결로 적고 바로 커밋한다.

    일하는 세션으로 커밋하면 반쯤 바꾼 하루치까지 함께 저장된다.

    Args:
        session: 어느 DB 인지 알려 줄 세션.
        run_id: 실행 기록 번호.
        progress: 화면에 보일 진행 값.
    """
    with session.get_bind().begin() as conn:
        conn.execute(update(NaverSettleSyncRun)
                     .where(NaverSettleSyncRun.id == run_id)
                     .values(stats={"progress": progress}))


def replace_partition(session: Session, model: Any, *, channel: str, axis_column: Any,
                      axis_value: date, rows: list[dict], run_id: Optional[int] = None,
                      now: Optional[datetime] = None) -> Optional[dict]:
    """그 채널의 하루치 줄을 지우고 ``rows`` 를 넣는다. 둘은 한 트랜잭션이다.

    지우기 전의 줄 수나 금액 합계가 새것과 다르면 소급 변경으로 본다. 옛 줄이 없으면 처음 넣는
    것이므로 변경으로 세지 않는다.

    Args:
        session: DB 세션. commit 은 부르는 쪽이 한다.
        model: 대상 모델 클래스.
        channel: 채널 코드.
        axis_column: 하루치를 가르는 날짜 칸(모델의 컬럼).
        axis_value: 바꿀 날짜.
        rows: :func:`build_row` 결과 목록.
        run_id: 실행 기록 id. 외래 키로 묶여 있지는 않다.
        now: 넣은 시각으로 적을 값(없으면 지금).

    Returns:
        소급 변경이면 앞뒤 줄 수와 금액을 담은 dict, 아니면 None.
    """
    total_attr = PARTITION_TOTAL_ATTR[model.__tablename__]
    scope = (model.channel == channel, axis_column == axis_value)
    old_count, old_total = _partition_totals(session, model, total_attr, scope)
    session.query(model).filter(*scope).delete(synchronize_session=False)
    stamp = now or now_utc_naive()
    for row in rows:
        session.add(model(channel=channel, sync_run_id=run_id, synced_at=stamp, **row))
    new_total = sum((q(row.get(total_attr)) for row in rows), Decimal("0.00"))
    if old_count and (old_count != len(rows) or q(old_total) != new_total):
        return {"table": model.__tablename__, "date": axis_value.isoformat(),
                "old_total": str(q(old_total)), "new_total": str(new_total),
                "old_count": int(old_count), "new_count": len(rows)}
    return None


def _partition_totals(session: Session, model: Any, total_attr: str,
                      scope: tuple) -> tuple[int, Decimal]:
    """바꾸기 전 하루치의 ``(줄 수, 금액 합계)``."""
    column = getattr(model, total_attr)
    row = (session.query(func.count(model.id), func.sum(column))
           .filter(*scope).one())
    return int(row[0] or 0), q(row[1])


def link_ids_by_product_order(session: Session, product_order_ids: Sequence[str], *,
                 channel: str) -> dict[str, tuple[Optional[int], Optional[int]]]:
    """상품주문번호마다 ``(link_id, order_id)`` 를 찾는다. 한 건씩 묻지 않고 여러 번호를 한꺼번에 조회한다."""
    found: dict[str, tuple[Optional[int], Optional[int]]] = {}
    for start in range(0, len(product_order_ids), MATCH_CHUNK):
        chunk = list(product_order_ids[start:start + MATCH_CHUNK])
        if not chunk:
            continue
        rows = (session.query(ExternalOrderLink.external_id, ExternalOrderLink.id,
                              ExternalOrderLink.order_id)
                .filter(ExternalOrderLink.channel == channel,
                        ExternalOrderLink.external_id.in_(chunk))
                .all())
        for external_id, link_id, order_id in rows:
            found[str(external_id)] = (int(link_id), int(order_id) if order_id else None)
    return found
