"""채널톡 보내기 구역에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 이 구역의 옛 코드를 지울 때 함께 지운다.

이 구역은 화면이 없고 주소만 있다. 보내기 단추는 주문 · 도면 · AS 화면 구역에 있어서 모양과 누르기는 거기서 견준다.
"""
from __future__ import annotations

from tools.qa.area_profiles import ApiRun, AreaProfile
from tools.qa.real_orders import plan

PROFILE = AreaProfile(
    page="/api/channel/health",
    root="body",
    fixture="channel_push",
    tests="channel_push.txt",
    new_mark=None,
    api=(
        ApiRun("read", "channel_push_read.txt"),
        ApiRun("read-pg", "channel_push_read.txt", pg=True),
        ApiRun("send", "channel_push_send.txt"),
        ApiRun("send-pg", "channel_push_send.txt", pg=True),
        ApiRun("busy-pg", "channel_push_busy.txt", pg=True)),
    stage_addresses=plan(
        "/api/channel/health", "/api/channel/admin/delivery-status", "/api/channel/admin/delivery-status?limit=2",
        "/api/channel/admin/delivery-status?limit=abc", "/api/channel/push-preview?order_id={order}",
        "/api/channel/push-preview?order_id={order}&push_kind=as",
        "/api/channel/push-preview?order_id={order}&push_kind=drawing_room", most=40))
