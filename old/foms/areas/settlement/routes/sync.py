"""네이버 정산 동기화의 주소."""

from __future__ import annotations

from flask import Response, request

from foms.areas.settlement.routes.access import refuse_other_teams, refuse_reader
from foms.areas.settlement.service.sync import (
    STATE_QUEUED,
    STATE_UNAVAILABLE,
    backfill_start,
    latest_progress,
    request_sync,
)
from foms.core.answers import done, refused
from foms.core.auth import current_user, login_required
from foms.core.clock import get_today_kst
from foms.core.db import get_db

__all__ = ["NEW_VIEWS"]

SYNC_UNAVAILABLE_MESSAGE = "지금은 동기화할 수 없습니다. 잠시 뒤 다시 시도하세요."


@login_required
def sync_now() -> Response | tuple[Response, int]:
    """"지금 동기화". 대기열에 넣기만 하고 바로 답한다.

    요청 몸에 ``backfill_from`` 을 적으면 그 날부터 다시 받는다. 적지 않아도 된다.
    """
    user = current_user()
    if denied := refuse_other_teams(user):
        return denied
    payload = request.get_json(silent=True)
    payload = payload if isinstance(payload, dict) else {}
    today = get_today_kst()
    try:
        backfill_from = backfill_start(payload.get("backfill_from"), today)
    except ValueError as exc:
        return refused(str(exc), 400)
    state, job_id = request_sync(int(user.id), backfill_from, today)
    if state == STATE_UNAVAILABLE:
        return refused(SYNC_UNAVAILABLE_MESSAGE, 503)
    return done({"queued": state == STATE_QUEUED, "reason": state, "job_id": job_id})


@login_required
def sync_progress() -> Response | tuple[Response, int]:
    """동기화가 지금 어디까지 왔는지 답한다.

    화면이 2초마다 부르므로 열람 기록을 남기지 않는다.
    """
    if denied := refuse_reader(current_user()):
        return denied
    return done(latest_progress(get_db()))


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "settlement_channel_api.api_settlement_channel_sync": sync_now,
    "settlement_channel_api.api_settlement_channel_sync_progress": sync_progress,
}
