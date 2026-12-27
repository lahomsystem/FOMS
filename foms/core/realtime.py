"""열려 있는 화면에 바로 알리는 연결(Socket.IO)을 찾는 문."""

from __future__ import annotations

from typing import Any

from flask import current_app, has_app_context

__all__ = ["has_app_context", "live_socket"]


def live_socket() -> Any:
    """열려 있는 화면에 신호를 보내는 연결을 돌려준다. 연결 없이 띄운 서버면 None 이다.

    앱을 띄우지 않는 워커에는 연결이 없다. 그런 곳에서도 불리는 코드는 먼저 `has_app_context` 로 묻는다.

    Raises:
        RuntimeError: 앱 밖에서 불렀을 때.
    """
    return current_app.config.get("_SOCKETIO_INSTANCE")
