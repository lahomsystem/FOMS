"""production_change.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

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
    """알림 제목 앞부분 ``[생산] <종류> — `` — row 에 종류 칸이 없어 제목으로 종류를 가른다."""
    return f"[생산] {label} — "


def _same(col: Any, value: Any) -> Any:
    return col.is_(None) if value is None else col == value


def _find_recent_notification(
    db: Session, order_id: int, target: Tuple[Optional[str], Optional[str], Optional[str]], *,
    now: _dt.datetime, fact_kind: Optional[str], label: str,
) -> Optional[Notification]:
    """동일 order+type+**받는 곳** 60초 내 최근 생산 알림이 **같은 종류**면 돌려준다(actor 무관).

    받는 곳(팀 · 담당 이름 · 역할)을 조건에 넣지 않으면 row 중 id 가 큰 하나만 잡혀 다른 row 가 매번 새로
    생성된다(하나는 merge, 다른 하나는 중복). debounce 는 row 단위 개념이므로 row 를 가르는 축을 그대로 따라간다.

    종류는 가장 최근 row 하나만 본다. 종류를 안 보면 '도면 바뀜' 직후의 '시공일 변경'이
    앞 row 제목을 덮어 벨에서 도면 기록이 사라지고, 합친 것으로 쳐서 폰 알림도 안 나갔다
    (2026-10-27 스테이징 실측). 더 앞의 같은 종류 row 로 거슬러 합치지 않는 것은 최신 변경이
    벨 맨 위에 새 줄로 보이게 하려는 것이다.

    종류 맞추기는 사실 칸(``facts.kind``)이 정본이다. 사실 칸이 없는 옛 줄은 제목 앞머리로 맞춘다
    (:func:`production_change_kind`). 새 줄의 사실 칸을 못 적었을 때(``fact_kind`` 없음)도 제목 앞머리로 맞춘다.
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
