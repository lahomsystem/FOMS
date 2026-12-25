"""정산 동기화의 상태 · 실행 기록 · 받아 온 줄을 읽고 쓴다."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Optional, Sequence

from sqlalchemy import func
from sqlalchemy.orm import Session

from foms.areas.naver.schemas.settle_fields import PARTITION_TOTAL_ATTR, SETTING_KEY, _MATCH_CHUNK, _q
from foms.services.datetime_kst import now_utc_naive
from models import ExternalOrderLink, SystemSetting


def read_settle_state(session: Session) -> dict[str, Any]:
    """저장된 정산 동기화 상태를 준다(없으면 빈 dict).

    Args:
        session: DB 세션.

    Returns:
        상태 dict(``coverage_from``·``coverage_to``·``vat_final_month`` 등).
    """
    row = session.get(SystemSetting, SETTING_KEY)
    value = row.setting_value if row is not None else None
    return dict(value) if isinstance(value, dict) else {}


def write_settle_state(session: Session, state: dict[str, Any]) -> None:
    """상태 행을 만들거나 갱신한다(커밋은 호출자).

    Args:
        session: DB 세션.
        state: 통째로 저장할 상태 dict.
    """
    row = session.get(SystemSetting, SETTING_KEY)
    if row is None:
        session.add(SystemSetting(
            setting_key=SETTING_KEY, setting_value=dict(state),
            description="네이버 채널 정산 동기화 상태 (SETTLE-CHANNEL-01)",
        ))
    else:
        row.setting_value = dict(state)
        row.version = int(row.version or 1) + 1
    session.flush()


def replace_partition(session: Session, model: Any, *, channel: str, axis_column: Any,
                      axis_value: date, rows: list[dict], run_id: Optional[int] = None,
                      now: Optional[datetime] = None) -> Optional[dict]:
    """``(channel, axis_value)`` 파티션을 지우고 ``rows`` 를 넣는다(같은 트랜잭션).

    교체 **직전** 합계를 재어 새 합계와 다르면 소급 변경으로 판정한다. 옛 행이 0건이면
    첫 적재이므로 변경으로 세지 않는다.

    Args:
        session: DB 세션(커밋은 호출자).
        model: 대상 모델 클래스.
        channel: 채널 코드.
        axis_column: 파티션 축 컬럼(InstrumentedAttribute).
        axis_value: 파티션 축 값(날짜).
        rows: :func:`build_row` 결과 목록.
        run_id: 실행 이력 id(소프트 참조).
        now: 적재 시각(미지정이면 지금).

    Returns:
        소급 변경 dict 또는 None.
    """
    total_attr = PARTITION_TOTAL_ATTR[model.__tablename__]
    scope = (model.channel == channel, axis_column == axis_value)
    old_count, old_total = _partition_totals(session, model, total_attr, scope)
    session.query(model).filter(*scope).delete(synchronize_session=False)
    stamp = now or now_utc_naive()
    for row in rows:
        session.add(model(channel=channel, sync_run_id=run_id, synced_at=stamp, **row))
    new_total = sum((_q(row.get(total_attr)) for row in rows), Decimal("0.00"))
    if old_count and (old_count != len(rows) or _q(old_total) != new_total):
        return {"table": model.__tablename__, "date": axis_value.isoformat(),
                "old_total": str(_q(old_total)), "new_total": str(new_total),
                "old_count": int(old_count), "new_count": len(rows)}
    return None


def _partition_totals(session: Session, model: Any, total_attr: str,
                      scope: tuple) -> tuple[int, Decimal]:
    """교체 전 파티션의 ``(행수, 금액 합)`` 을 잰다."""
    column = getattr(model, total_attr)
    row = (session.query(func.count(model.id), func.sum(column))
           .filter(*scope).one())
    return int(row[0] or 0), _q(row[1])


def _fetch_links(session: Session, product_order_ids: Sequence[str], *,
                 channel: str) -> dict[str, tuple[Optional[int], Optional[int]]]:
    """상품주문번호 → ``(link_id, order_id)`` 지도를 배치 조회로 만든다(N+1 금지)."""
    found: dict[str, tuple[Optional[int], Optional[int]]] = {}
    for start in range(0, len(product_order_ids), _MATCH_CHUNK):
        chunk = list(product_order_ids[start:start + _MATCH_CHUNK])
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
