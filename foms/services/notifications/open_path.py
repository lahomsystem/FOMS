"""알림 여는 길 주소 한 줄 — 다른 알림 모듈을 하나도 가져오지 않는 맨 아래 모듈.

``link_target`` 이 협력사 알림 · 카카오 모듈을 거쳐 ``push_sender`` 를 다시 부르는 고리가 있어, 폰 알림을 만드는
쪽(``push_sender``)이 이 주소만 필요할 때는 여기서 가져간다. ``link_target`` 이 같은 이름으로 다시 내보낸다.
"""
from __future__ import annotations


def open_path(notification_id: int) -> str:
    """폰 알림 · 알림 창이 싣는 여는 길."""
    return f"/erp/notifications/{int(notification_id)}/open"
