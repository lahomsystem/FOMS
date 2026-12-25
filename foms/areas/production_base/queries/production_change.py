"""합칠 수 있는 최근 생산 변경 알림을 찾는다."""

from __future__ import annotations

import datetime as _dt
from typing import Any, Optional, Tuple

from sqlalchemy.orm import Session

from foms.areas.production_base.schemas.production_change import (
    DEBOUNCE_SECONDS,
    NOTIFICATION_TYPE,
)
from foms.services.notifications.facts import read_facts
from foms.services.notifications.type_catalog import production_change_kind
from models import Notification


def _title_prefix(label: str) -> str:
    """알림 제목 앞부분 ``[생산] <종류> — ``. 알림 표에 종류 칸이 없어 제목으로 종류를 가른다."""
    return f"[생산] {label} — "


def _same(col: Any, value: Any) -> Any:
    return col.is_(None) if value is None else col == value


def _find_recent_notification(
    db: Session, order_id: int, target: Tuple[Optional[str], Optional[str], Optional[str]], *,
    now: _dt.datetime, fact_kind: Optional[str], label: str,
) -> Optional[Notification]:
    """같은 주문 · 같은 받는 곳에 60초 안에 나간 최근 알림이 **같은 종류**면 돌려준다. 누가 바꿨는지는 보지 않는다.

    - 받는 곳을 조건에서 빼면 여러 받는 곳 가운데 하나만 잡혀, 나머지는 알림이 매번 새로 생긴다.
    - 종류를 안 보면 '도면 바뀜' 바로 뒤의 '시공일 변경'이 앞 줄을 덮어 도면 기록이 사라지고 폰 알림도 안 나간다.
    - 가장 최근 한 줄만 본다. 더 앞줄에 합치면 최신 변경이 벨 맨 위에 새 줄로 보이지 않는다.

    종류는 ``facts.kind`` 로 맞추고, 그 칸이 없는 줄은 제목 앞머리로 맞춘다.
    """
    team, manager, role = target
    prev = (
        db.query(Notification)
        .filter(
            Notification.order_id == order_id,
            Notification.notification_type == NOTIFICATION_TYPE,
            _same(Notification.target_team, team),
            _same(Notification.target_manager_name, manager),
            _same(Notification.target_role, role),
        )
        .order_by(Notification.id.desc())
        .first()
    )
    if prev is None or prev.created_at is None:
        return None
    if (now - prev.created_at).total_seconds() > DEBOUNCE_SECONDS:
        return None
    prev_kind = production_change_kind(prev.title, read_facts(prev))
    new_kind = fact_kind or production_change_kind(f"{_title_prefix(label)}x", None)
    if prev_kind is None or prev_kind != new_kind:
        return None
    return prev
