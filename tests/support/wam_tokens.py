"""WAM 시험용 토큰 만들기 — 제품 코드엔 발급 함수가 없고, 확인 쪽(short link · session)만 살아 있다."""

from __future__ import annotations

import time
import uuid

from foms.services.channel_security import _wam_serializer


def make_short_link_token(order_id: int, manager_id: str = "wam_viewer") -> str:
    """short link 토큰. 기본 값은 주문 번호만 담은 가장 짧은 모양이다."""
    if manager_id == "wam_viewer":
        return _wam_serializer("shortlink").dumps(int(order_id))
    return _wam_serializer("shortlink").dumps({"o": int(order_id), "m": manager_id})


def make_session_token(manager_id: str, order_id: int | None = None, **claims) -> str:
    """session 쿠키 토큰."""
    payload = {
        "manager_id": manager_id,
        "order_id": order_id,
        "iat": time.time(),
        "token_type": "wam_session",
        "source": "session_cookie",
        "nonce": uuid.uuid4().hex,
        **claims,
    }
    return _wam_serializer("session").dumps(payload)
