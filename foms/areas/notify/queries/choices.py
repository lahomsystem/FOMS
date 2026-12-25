"""누가 어떤 알림 줄을 껐는지 DB 에서 읽고, 끄려는 값이 되는지 가린다."""

from __future__ import annotations

from typing import Any, Iterable, Optional

from sqlalchemy import func, select

from foms.areas.notify.schemas.choices import (
    _BY_KEY,
    ADMIN_GUARDED_KEYS,
    LAST_ADMIN_MESSAGE,
    _clean,
    item_key_for_type,
)
from models import User


def off_keys_by_user(db: Any, user_ids: Iterable[Any]) -> dict[int, frozenset[str]]:
    """주어진 사람 가운데 끈 줄이 하나라도 있는 사람 → 끈 줄 이름. 한 번의 조회.

    ``db`` 는 세션이어도 되고 엔진 연결이어도 된다(커밋 뒤 훅처럼 세션을 못 쓰는 자리 — realtime_notifications).
    """
    ids = {int(uid) for uid in user_ids if uid is not None}
    if not ids:
        return {}
    rows = db.execute(  # perf-ok: bounded by recipient ids
        select(User.id, User.notification_off).where(User.id.in_(ids), User.notification_off.isnot(None))).all()
    out: dict[int, frozenset[str]] = {}
    for uid, value in rows:
        off = _clean(value)
        if off:
            out[int(uid)] = off
    return out


def users_who_turned_off(db: Any, user_ids: Iterable[Any], notification_type: Any) -> set[int]:
    """주어진 사람 가운데 이 알림 종류의 줄을 끈 사람 id — 한 번의 조회. 종류가 어느 줄에도 없으면 빈 집합."""
    key = item_key_for_type(notification_type)
    if key is None:
        return set()
    return {uid for uid, off in off_keys_by_user(db, user_ids).items() if key in off}


def _is_active_admin(user: Any) -> bool:
    return bool(getattr(user, "is_active", False)) and str(getattr(user, "role", "") or "").strip().upper() == "ADMIN"


def validate_off(db: Any, user: Any, off_keys: Optional[list[str]]) -> Optional[str]:
    """이 저장 때문에 관리 줄을 켠 활성 관리자가 0명이 되면 막는 한글 문장, 괜찮으면 ``None``.

    저장 전에 한 명 이상이던 줄이 저장 뒤 0명이 될 때만 막는다.
    이미 0명인 줄은 이 저장 탓이 아니니 막지 않는다 — 직원 저장까지 막히지 않게.

    Args:
        db: 세션.
        user: 저장하려는 사람(역할 · 활성은 저장할 값으로 채워 넘긴다). 저장 뒤 활성 관리자가 아니면 세지 않는다.
        off_keys: 저장할 끈 줄 이름 목록(:func:`normalize_off` 결과).
    """
    new_off = _clean(off_keys or [])
    me = getattr(user, "id", None)
    me = int(me) if me is not None else None
    with db.no_autoflush:  # 저장 전 값(DB 에 있는 그대로)을 센다 — 세션에서 고친 칸이 먼저 써지지 않게
        rows = (db.query(User.id, User.notification_off)
                .filter(func.upper(User.role) == "ADMIN", User.is_active == True)  # noqa: E712 — SQL 조건이라 is True 로 쓸 수 없다
                .all())  # perf-ok: 관리자 수만큼(수 명)
    before = [_clean(value) for (uid, value) in rows]
    after = [_clean(value) for (uid, value) in rows if uid != me]
    if _is_active_admin(user):
        after.append(new_off)
    for key in ADMIN_GUARDED_KEYS:
        had = sum(1 for off in before if key not in off)
        has = sum(1 for off in after if key not in off)
        if has == 0 and had > 0:
            return LAST_ADMIN_MESSAGE.format(label=_BY_KEY[key].label)
    return None
