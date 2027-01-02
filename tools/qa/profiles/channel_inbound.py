"""채널톡 받기 구역에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 이 구역의 옛 코드를 지울 때 함께 지운다.

이 구역은 화면이 없다. 채널톡이 부르는 주소와 짧은 링크, 대기열 일꾼이 하는 일을 견준다.
"""
from __future__ import annotations

from tools.qa.area_profiles import ApiRun, AreaProfile

#: 옛 문지기가 앞에 있으면 새 문지기의 거절이 드러나지 않는다. 새 문지기만 두고도 견준다.
NEW_GATE_ALONE = ("FOMS_FIXTURE_NEW_GATE_ALONE=1",)

PROFILE = AreaProfile(
    page="/channel/wam/",
    root="body",
    fixture="channel_inbound",
    tests="channel_inbound.txt",
    new_mark=None,
    api=(
        ApiRun("all", "channel_inbound.txt"),
        ApiRun("all-pg", "channel_inbound.txt", pg=True),
        ApiRun("new-gate", "channel_inbound.txt", env=NEW_GATE_ALONE)),
    # 채널톡이 부르는 나머지 주소는 서명이 있어야 열린다. `/w/<토큰>` 은 짧은 링크라 여기서 만들 수 없다.
    stage_addresses=lambda _get: [
        "/channel/wam/", "/channel/wam/?launch_token=abc", "/w/broken-token", "/api/channel/functions", "/api/channel/functions/v1",
        "/api/channel/webhooks"])
