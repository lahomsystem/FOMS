from __future__ import annotations

from foms.areas.alerts.routes import (
    admin_send,
    bell,
    bell_write,
    open,
    push,
    send,
    urgent,
)

__all__ = ["NEW_VIEWS"]

#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    **admin_send.NEW_VIEWS,
    **bell.NEW_VIEWS,
    **bell_write.NEW_VIEWS,
    **open.NEW_VIEWS,
    **push.NEW_VIEWS,
    **send.NEW_VIEWS,
    **urgent.NEW_VIEWS,
}
