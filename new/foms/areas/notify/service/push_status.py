"""사람마다 휴대폰 알림을 받을 수 있는 상태인지 모아 보여 준다."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from foms.areas.notify.queries.push import (
    _last_push_times,
    _subscription_aggregates,
    _team_users,
)
from foms.services.datetime_kst import format_datetime_kst
from foms.services.orders.order_mutation_policy import normalize_team


def subscription_status_rows(db: Any, team: Optional[str] = None) -> List[Dict[str, Any]]:
    """팀(기본 SALES) 활성 사용자별 web push 구독 상태 행(쿼리 최대 3회).

    팀 비교는 ``normalize_team`` 을 거친다 — 옛 표기 MEASURE 계정도 SALES 로 센다
    (권한 판정과 같은 규칙). endpoint 원문·키는 행에 싣지 않는다. 시각은 KST 문자열.

    :param db: 세션
    :param team: 팀 코드(빈 값이면 SALES)
    :return: [{user_id, name, username, team, active_subscriptions, last_seen_at,
              platform, permission_state, last_push_at}] (이름순)
    """
    users = _team_users(db, normalize_team(team) or "SALES")
    ids = [int(u.id) for u in users]
    subs = _subscription_aggregates(db, ids) if ids else {}
    last_push = _last_push_times(db, ids) if ids else {}
    rows: List[Dict[str, Any]] = []
    for u in sorted(users, key=lambda x: ((x.name or ""), int(x.id))):
        agg = subs.get(int(u.id)) or {"count": 0, "last_seen": None}
        rows.append(
            {
                "user_id": int(u.id),
                "name": u.name,
                "username": u.username,
                "team": (u.team or "").strip().upper(),
                "active_subscriptions": int(agg["count"]),
                "last_seen_at": format_datetime_kst(agg["last_seen"], "%Y-%m-%d %H:%M"),
                "platform": agg.get("platform"),
                "permission_state": agg.get("permission_state"),
                "last_push_at": format_datetime_kst(
                    last_push.get(int(u.id)), "%Y-%m-%d %H:%M"
                ),
            }
        )
    return rows
