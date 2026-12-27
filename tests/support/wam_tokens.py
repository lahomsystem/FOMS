"""WAM 시험용 토큰 만들기 — 제품 코드엔 발급 함수가 없고, 확인 쪽(short link)만 살아 있다."""

from __future__ import annotations

from tests.support.channel_inbound_paths import _wam_serializer


def make_short_link_token(order_id: int, manager_id: str = "wam_viewer") -> str:
    """short link 토큰. 기본 값은 주문 번호만 담은 가장 짧은 모양이다."""
    if manager_id == "wam_viewer":
        return _wam_serializer("shortlink").dumps(int(order_id))
    return _wam_serializer("shortlink").dumps({"o": int(order_id), "m": manager_id})
