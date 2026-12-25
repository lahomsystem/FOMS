"""lang_reply.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

from flask import g, has_request_context

from foms.areas.production_base.service.lang import KO, user_lang


def reply_lang() -> str:
    """이 요청의 답 언어 — 누른 계정 언어(태블릿 · PC 같다), 요청 밖은 한글."""
    if not has_request_context():
        return KO
    return user_lang(getattr(g, "current_user", None))
