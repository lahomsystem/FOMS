"""User last-seen tracking (LAST-SEEN-01).

`User.last_login` used to be written only by the login route, but sessions are
permanent for `FOMS_SESSION_DAYS` (30 by default) and refresh on every request,
so a daily user could go months without logging in again and the admin user list
showed a timestamp frozen in the past.

This module keeps that same column tracking the user's *most recent activity*
instead. The true login moment is still audited in the security log
(`LOGIN_OK`), so no history is lost by the change.

Writes are throttled per session (default 5 minutes) so a normal page load costs
no extra UPDATE.

The work is split in two so that one request never holds two DB connections:
`touch_last_seen` only marks the request, and `write_last_seen` writes after the
request has given its own connection back. Writing while the request still held
one could stall a whole worker: when as many requests as the pool has
connections came due at once, each waited for a second connection that none of
them would release until the pool timeout.
"""

from __future__ import annotations

import os
import time
from typing import Any

from flask import g, session
from sqlalchemy import update

from foms.services.datetime_kst import now_utc_naive
from foms.services.error_logging import log_handled_exception

_SESSION_KEY = "last_seen_touch_ts"
_PENDING_KEY = "last_seen_user_id"
_DEFAULT_INTERVAL_SECONDS = 300


def touch_interval_seconds() -> int:
    """Minimum seconds between two last-seen writes for one session."""
    raw = os.environ.get("FOMS_LAST_SEEN_TOUCH_SECONDS", "") or ""
    try:
        value = int(raw)
    except (TypeError, ValueError):
        return _DEFAULT_INTERVAL_SECONDS
    return max(0, value)


def touch_last_seen(user: Any) -> bool:
    """Mark `user` as active now, at most once per throttle window.

    Nothing is written yet. The session mark has to be set here because the
    session cookie is already sent by the time `write_last_seen` runs.

    Args:
        user: The `User` row for the current request (may be ``None``).

    Returns:
        True when a write is due for this request, False when throttled or skipped.
    """
    user_id = getattr(user, "id", None)
    if not user_id:
        return False

    interval = touch_interval_seconds()
    now_ts = time.time()
    last_ts = session.get(_SESSION_KEY)
    if isinstance(last_ts, (int, float)) and (now_ts - last_ts) < interval:
        return False

    setattr(g, _PENDING_KEY, user_id)
    session[_SESSION_KEY] = now_ts
    return True


def write_last_seen(_error: BaseException | None = None) -> None:
    """Write the time marked by `touch_last_seen` (app-context teardown).

    Must run after `close_db`, which is where a request returns its connection.
    The write uses its own short-lived connection: committing the request's ORM
    session would expire and detach rows the caller may still hold.
    """
    user_id = g.pop(_PENDING_KEY, None)
    if user_id is None:
        return

    from db import engine
    from models import User

    try:
        with engine.begin() as conn:
            conn.execute(
                update(User).where(User.id == user_id).values(last_login=now_utc_naive())
            )
    except Exception:
        # A last-seen write must never break the request it rides on, but the
        # failure still has to be visible in the server log (fail-open policy).
        log_handled_exception("user_activity.write_last_seen")
