"""채널톡에 이미 나간 짧은 링크와, 문 닫은 옛 작은 창의 주소."""

from __future__ import annotations

from flask import redirect, render_template, url_for
from flask.typing import ResponseReturnValue

from foms.areas.channel_inbound.service.wam_tokens import verify_wam_short_link_token

WAM_RETIRED_MESSAGE = "Channel WAM page has been retired. Use the mobile ERP order detail."


def wam_retired() -> ResponseReturnValue:
    """채널톡 앱 설정에 옛 주소가 남아 있을 수 있어 문을 닫았다고 알려 준다."""
    return render_template("channel/wam_error.html", message=WAM_RETIRED_MESSAGE), 410


def redirect_short_wam_link(token: str) -> ResponseReturnValue:
    """짧은 링크를 휴대폰 주문 상세로 넘겨 준다."""
    payload = verify_wam_short_link_token(token)
    if not payload:
        return render_template("channel/wam_error.html", message="Invalid or expired link"), 401

    return redirect(url_for("erp_dashboard.erp_order_mobile_detail", order_id=int(payload["order_id"])))
