"""고객이 계약서를 볼 때마다 그때 내용을 기록한다."""

from __future__ import annotations

from typing import Any, Mapping, Optional

from sqlalchemy.orm import Session

from foms.areas.share.queries.history import latest_row
from foms.areas.share.schemas.history import HISTORY_KINDS, SOURCE_LIVE, SOURCE_STORED, content_hash
from foms.core.clock import now_utc_naive
from models import OrderShareSnapshot


def record_snapshot_view(
    session: Session,
    row: Any,
    snapshot: Mapping[str, Any],
    *,
    source: str = SOURCE_LIVE,
) -> Optional[OrderShareSnapshot]:
    """열람 1회를 원장에 반영한다 — 내용이 바뀐 순간에만 새 행을 만든다.

    최신 행과 내용이 같으면 ``last_viewed_at``/``view_count`` 만 갱신한다(무한 증식 방지).
    commit 은 하지 않는다.

    :param session: DB 세션.
    :param row: 공유 토큰 행(``OrderShareToken``).
    :param snapshot: 화면에 렌더된 계약서 dict.
    :param source: ``SOURCE_LIVE`` 또는 ``SOURCE_STORED``.
    :return: 새로 만든 행, 갱신한 기존 행, 또는 대상 아님이면 ``None``.
    """
    kind = getattr(row, 'kind', None)
    if kind not in HISTORY_KINDS:
        return None
    if not isinstance(snapshot, Mapping) or not snapshot:
        return None

    digest = content_hash(snapshot)
    now = now_utc_naive()
    latest = latest_row(session, int(row.id))
    if latest is not None and latest.content_hash == digest:
        latest.last_viewed_at = now
        latest.view_count = (latest.view_count or 0) + 1
        return latest

    created = OrderShareSnapshot(
        share_token_id=int(row.id),
        order_id=int(row.order_id),
        kind=str(kind),
        content_hash=digest,
        snapshot=dict(snapshot),
        source=(source if source in (SOURCE_LIVE, SOURCE_STORED) else SOURCE_LIVE),
        first_viewed_at=now,
        last_viewed_at=now,
        view_count=1,
    )
    session.add(created)
    return created
