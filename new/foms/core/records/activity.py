"""직원이 마지막으로 쓴 때를 적는다.

``User.last_login`` 에는 로그인한 때가 아니라 마지막으로 쓴 때가 들어간다. 로그인한 때는 보안 기록의 ``LOGIN_OK`` 에 있다.
"""

from __future__ import annotations

import os
import time
from typing import Any

from flask import session
from sqlalchemy import update

from foms.core.records.errors import log_handled_exception
from foms.services.datetime_kst import now_utc_naive
from models import User

_SESSION_KEY = "last_seen_touch_ts"
_DEFAULT_INTERVAL_SECONDS = 300


def touch_interval_seconds() -> int:
    """한 사람의 마지막 사용 때를 다시 적기까지 기다리는 초. 설정이 없거나 틀리면 5분이다."""
    raw = os.environ.get("FOMS_LAST_SEEN_TOUCH_SECONDS", "") or ""
    try:
        value = int(raw)
    except (TypeError, ValueError):
        return _DEFAULT_INTERVAL_SECONDS
    return max(0, value)


def touch_last_seen(user: Any) -> bool:
    """이 직원이 방금 썼다고 적고, 적었으면 참을 돌려준다.

    요청의 DB 연결이 아니라 따로 연 연결에 적는다. 요청의 연결을 확정하면 이미 읽어 둔 자료를
    부르는 쪽이 더 쓸 수 없게 된다.
    """
    user_id = getattr(user, "id", None)
    if not user_id:
        return False

    interval = touch_interval_seconds()
    now_ts = time.time()
    last_ts = session.get(_SESSION_KEY)
    if isinstance(last_ts, (int, float)) and (now_ts - last_ts) < interval:
        return False

    from db import engine  # noqa: PLC0415 — 돌고 있을 때 바꾼 값을 따라가야 해서 부를 때마다 읽는다

    try:
        with engine.begin() as conn:
            conn.execute(
                update(User).where(User.id == user_id).values(last_login=now_utc_naive())
            )
    except Exception:  # noqa: BLE001 — 마지막 사용 때를 못 적어도 하던 요청은 이어 가고 까닭만 로그에 남긴다
        log_handled_exception("user_activity.touch_last_seen")
        return False

    session[_SESSION_KEY] = now_ts
    return True
