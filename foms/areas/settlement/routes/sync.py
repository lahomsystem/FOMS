"""네이버 정산 동기화의 주소."""

from __future__ import annotations

from flask import Response, request

from foms.areas.settlement.service.sync import latest_progress
from foms.core.answers import done, refused
from foms.core.auth import current_user, is_accounting_or_admin, login_required
from foms.core.db import get_db
from foms.services.common.partner_order_filter import partner_filter_value

__all__ = ["NEW_VIEWS"]

_DENIED = "정산 대시보드 열람 권한이 없습니다."
_PARTNER_FILTERED = "네이버 채널 원장은 전체 채널 자료입니다. 협력사 필터를 해제한 뒤 확인해 주세요."


@login_required
def sync_progress() -> Response | tuple[Response, int]:
    """동기화가 지금 어디까지 왔는지 답한다.

    화면이 2초마다 부르므로 열람 기록을 남기지 않는다.
    """
    if not is_accounting_or_admin(current_user()):
        return refused(_DENIED, 403)
    if partner_filter_value(request):
        return refused(_PARTNER_FILTERED, 400)
    return done(latest_progress(get_db()))


#: endpoint 이름 → 새 view.
NEW_VIEWS = {"settlement_channel_api.api_settlement_channel_sync_progress": sync_progress}
