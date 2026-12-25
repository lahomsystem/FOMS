"""알림을 만드는 자리 가운데 `foms/areas` 로 옮긴 곳. 옛 코드를 지울 때 함께 지운다."""

from __future__ import annotations

#: 새 자리 → 옛 자리. 만드는 알림 종류는 같다.
_NEW_PLACES = {
    "foms/areas/alerts/service/send.py": "foms/api/notifications/__init__.py",
    "foms/areas/notify/service/draft_reminder.py": "foms/services/notifications/draft_send_reminder.py",
    "foms/areas/notify/service/installer_notices.py": "foms/services/notifications/installer_notices.py",
}


def with_new_places(sites: dict[str, set[str]]) -> dict[str, set[str]]:
    """옛 자리마다 적어 둔 알림 종류에 옮긴 자리의 것을 더해 준다."""
    return {**sites, **{new: sites[old] for new, old in _NEW_PLACES.items()}}
