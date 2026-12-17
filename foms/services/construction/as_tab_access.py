"""시공팀 기사님 AS 탭 문 — AS 담당 칸이 없어도 본인에게 걸린 AS 가 있으면 연다(사장님 12-17).

사장님 원문: "일반 시공자도 as 배정이 되면 김대수 처럼 AS 탭을 보여 줘(본인 것만 볼 수 있게)".

* AS 담당 칸(:func:`account_as_installer`)이 참이면 늘 연다(김대수).
* 그 밖 시공팀은 못 끝낸 AS 가운데 ``shipment.construction_workers`` 에 본인 이름 · 아이디가 든 건이
  하나라도 있으면 연다. 목록 · 상세 · 판정은 따로 본인 건만 거른다(:func:`is_my_as`).
* 모든 화면이 메뉴를 그릴 때 부르므로 사람마다 60초 기억한다(쿼리는 그 사이 0).
"""

from __future__ import annotations

import time
from typing import Any

from foms.services.construction.as_installer import AS_INSTALLER_TEAM, account_as_installer

_TTL_SEC = 60.0
_CACHE: dict[int, tuple[float, bool]] = {}


def _is_construction(user: Any) -> bool:
    return str(getattr(user, "team", "") or "").strip().upper() == AS_INSTALLER_TEAM


def _like_forms(keys: set[str], dialect: str) -> list[str]:
    """이름 그대로와 JSON 이스케이프 꼴(SQLite json_extract 는 한글을 \\uXXXX 로 낸다) — LIKE 의 % _ 는 이스케이프 없이 넓게 잡고 아래에서 다시 맞춘다."""
    import json

    forms = {key for key in keys}
    if dialect == "sqlite":  # PG(jsonb_extract_path_text)는 한글 그대로 — 거기선 \ 가 LIKE 이스케이프라 넣지 않는다
        forms |= {json.dumps(key)[1:-1] for key in keys}
    return sorted(forms)


def _query_has_open_as(db: Any, user: Any) -> bool:
    """못 끝낸 AS 가운데 본인 이름이 기사 칸에 든 건이 있는지(LIKE 로 좁히고 :func:`is_my_as` 로 맞춘다)."""
    from sqlalchemy import or_

    from foms.services.as_dashboard_helpers import (
        _erp_as_incomplete_condition,
        _json_text_expr,
        erp_as_scope_condition,
    )
    from foms.services.construction.as_board import is_my_as
    from models import Order

    keys = {str(getattr(user, "name", "") or "").strip(), str(getattr(user, "username", "") or "").strip()}
    keys.discard("")
    if not keys:
        return False
    dialect = db.get_bind().dialect.name
    workers = _json_text_expr("shipment", "construction_workers", dialect_name=dialect)
    rows = (
        db.query(Order.id, workers.label("workers"))
        .filter(Order.active_filter(), erp_as_scope_condition(), _erp_as_incomplete_condition())
        .filter(or_(*[workers.like(f"%{form}%") for form in _like_forms(keys, dialect)]))
        .limit(50)
        .all()
    )
    for row in rows:
        raw = row.workers
        if isinstance(raw, str) and raw[:1] in ("[", "{"):
            import json

            try:
                raw = json.loads(raw)
            except ValueError:
                pass
        if is_my_as({"shipment": {"construction_workers": raw}}, user):
            return True
    return False


def has_open_as_assignment(db: Any, user: Any, *, now: float | None = None) -> bool:
    """본인에게 걸린 못 끝낸 AS 가 있는지(사람마다 60초 기억)."""
    uid = getattr(user, "id", None)
    if uid is None:
        return False
    clock = time.monotonic() if now is None else now
    hit = _CACHE.get(uid)
    if hit is not None and hit[0] > clock:
        return hit[1]
    value = _query_has_open_as(db, user)
    _CACHE[uid] = (clock + _TTL_SEC, value)
    return value


def clear_cache() -> None:
    """기억을 비운다(시험용)."""
    _CACHE.clear()


def account_sees_as_tab(user: Any, db: Any = None) -> bool:
    """시공팀 기사님이 AS 탭을 보는지 — AS 담당 칸, 또는 본인에게 걸린 못 끝낸 AS.

    Args:
        user: 사용자. None 허용.
        db: 세션(없으면 요청 세션을 쓴다).
    """
    if user is None or not _is_construction(user):
        return False
    if account_as_installer(user):
        return True
    if db is None:
        from foms.persistence.main.db import get_db

        db = get_db()
    try:
        return has_open_as_assignment(db, user)
    except Exception:  # noqa: BLE001 — 메뉴 그리기를 깨지 않는다(닫힌 쪽으로)
        import logging

        logging.getLogger(__name__).warning("AS 탭 문 확인 실패", exc_info=True)
        return False
