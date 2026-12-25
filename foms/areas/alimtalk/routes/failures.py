"""못 보낸 알림톡 화면의 주소."""

from __future__ import annotations

import datetime

from flask import render_template, request

from foms.areas.alimtalk.queries.failures import _orders_by_id, _outbox_status_by_key
from foms.areas.alimtalk.schemas.failures import _MEASURE_FAILED, _SHARE_TYPES
from foms.areas.alimtalk.service.failures import _is_failure, _row
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.datetime_kst import now_utc_naive
from foms.web.auth import role_required
from models import OrderEvent, User

# 페이지당 행 수 — 관리자 cold path 라 페이지네이션으로 충분하다(감사 화면과 같은 값).
_PER_PAGE = 50

# 기간 창 기본·상한(일). 창 없이 열면 order_events 전체를 훑는다 — 상한을 코드로 건다.
_DEFAULT_DAYS = 14
_MAX_DAYS = 90


@login_required
@role_required(["ADMIN"])
def alimtalk_failures():
    """손님에게 못 간 안내 목록 (관리자 전용, 읽기 전용).

    Returns:
        ``admin/alimtalk_failures.html`` 렌더 결과.
    """
    db = get_db()
    page = max(request.args.get("page", 1, type=int) or 1, 1)
    days = request.args.get("days", _DEFAULT_DAYS, type=int) or _DEFAULT_DAYS
    days = max(1, min(days, _MAX_DAYS))
    kind = (request.args.get("kind") or "all").strip()

    since = now_utc_naive() - datetime.timedelta(days=days)
    wanted = {
        "measure": [_MEASURE_FAILED],
        "share": list(_SHARE_TYPES),
    }.get(kind, [_MEASURE_FAILED, *_SHARE_TYPES])

    # 실패 판정은 payload 안(JSONB)이라 파이썬이 한다 — 인덱스 없는 JSONB 술어를 SQL 에
    # 넣지 않는다(성능 가드). 대신 인덱스가 있는 event_type·created_at 으로 먼저 좁히고,
    # 진행 중 표식이 섞여 있으니 페이지 크기보다 넉넉히 읽어 거른 뒤 자른다.
    scan_limit = _PER_PAGE * page + _PER_PAGE * 4
    candidates = (
        db.query(OrderEvent)
        .filter(OrderEvent.event_type.in_(wanted), OrderEvent.created_at >= since)
        .order_by(OrderEvent.created_at.desc(), OrderEvent.id.desc())
        .limit(scan_limit)
        .all()  # perf-ok: event_type·created_at 인덱스 + 기간 창 + 상한
    )
    failures = [event for event in candidates if _is_failure(event)]
    total = len(failures)
    events = failures[(page - 1) * _PER_PAGE: page * _PER_PAGE]

    orders = _orders_by_id(db, events)
    outbox_by_key = _outbox_status_by_key(db, events)
    actor_ids = {e.created_by_user_id for e in events if e.created_by_user_id}
    user_map = (
        {int(u.id): u for u in db.query(User).filter(User.id.in_(sorted(actor_ids))).all()}
        if actor_ids else {}
    )

    return render_template(
        "admin/alimtalk_failures.html",
        rows=[_row(e, orders, outbox_by_key, user_map) for e in events],
        page=page,
        total=total,
        total_pages=max((total + _PER_PAGE - 1) // _PER_PAGE, 1),
        days=days,
        kind=kind,
        max_days=_MAX_DAYS,
        # 상한까지 읽었으면 그 뒤가 더 있을 수 있다 — 화면이 "이게 전부"라고 말하지 않게 한다.
        truncated=len(candidates) >= scan_limit,
    )
