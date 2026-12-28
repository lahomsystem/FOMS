"""옛 채널톡 주문 화면(WAM)에서 남은 주소 두 개.

``/w/<token>`` 은 채널톡 메시지에 이미 나간 짧은 링크라 모바일 주문 상세로 넘겨 준다.
``/channel/wam/`` 은 채널톡 앱 설정에 주소가 남아 있을 수 있어 410 안내만 준다.
"""

from __future__ import annotations

from flask import Blueprint, redirect, render_template, url_for

from foms.services.channel_security import verify_wam_short_link_token

channel_shortlink_bp = Blueprint("channel_shortlink", __name__)

WAM_RETIRED_MESSAGE = "Channel WAM page has been retired. Use the mobile ERP order detail."


@channel_shortlink_bp.route("/channel/wam/")
def wam_retired():
    return render_template("channel/wam_error.html", message=WAM_RETIRED_MESSAGE), 410


@channel_shortlink_bp.route("/w/<token>")
def redirect_short_wam_link(token):
    payload = verify_wam_short_link_token(token)
    if not payload:
        return render_template("channel/wam_error.html", message="Invalid or expired link"), 401

    return redirect(url_for("erp_dashboard.erp_order_mobile_detail", order_id=int(payload["order_id"])))
