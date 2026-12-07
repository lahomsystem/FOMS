"""네이버 커머스 클라이언트 시험 도우미 — 전송만 주입한 진짜 클라이언트(복사본을 모았다)."""

from __future__ import annotations


def build_wire_client(transport):
    """전송을 주입한 진짜 클라이언트(서명 · 토큰은 돌지만 밖으로 안 나간다). `(client, transport)` 를 돌려준다."""
    import bcrypt

    from foms.services.integrations.naver_commerce.client import (
        MemoryTokenCache,
        NaverCommerceClient,
    )

    client = NaverCommerceClient("test-client-id",
                                 bcrypt.gensalt(rounds=4).decode("utf-8"),
                                 transport=transport,
                                 token_cache=MemoryTokenCache(),
                                 sleep=lambda _seconds: None)
    return client, transport
