"""생산 API 의 안내 · 거절 글을 누른 계정의 언어로(설계서 ``docs/specs/2026-12-03-production-english_SPEC.md`` §4-3).

``register(bp)`` 한 줄로 Blueprint 응답 뒤에 건다 — JSON 응답 몸의 ``error`` · ``message`` · ``data.message`` 가 서버가 만든 한글 문장이면
:func:`foms.services.production.lang_reply.reply_body` 가 문장째 영어로 바꾼다(표에 없는 글은 그대로 한글).

* 언어 = 누른 계정의 생산 화면 언어(:func:`~foms.services.production.lang.user_lang` — 스위치 꺼짐이면 늘 한글). PC(마우스, 쿠키
  ``foms_ptr=fine``)로 누른 요청은 한글이다 — PC 생산 화면은 다음 조각이라 화면이 한글이다(사장님 답 257, ``bind_production_lang`` 과 같은 판정).
* 한글이면 응답을 열어 보지도 않는다(바이트 그대로 · 쿼리 0 — 로그인한 계정 행은 이미 읽혀 있다).
* 저장되는 글(감사 · 바뀐 기록 · 알림)은 응답 몸이 아니라 손대지 않는다.
"""

from __future__ import annotations

import json
from typing import Any

from flask import g, has_request_context, request

from foms.services.production.lang import EN, KO, user_lang
from foms.services.production.lang_reply import reply_body

#: PC 꼴(마우스) 기기 쿠키 — ``pc_view._pointer`` 와 같은 값.
PC_POINTER = "fine"


def reply_lang() -> str:
    """이 요청의 답 언어 — 누른 계정 언어, PC 꼴 요청 · 요청 밖은 한글."""
    if not has_request_context() or request.cookies.get("foms_ptr") == PC_POINTER:
        return KO
    return user_lang(getattr(g, "current_user", None))


def localize_response(response: Any) -> Any:
    """응답 뒤 고리 — 영어 계정의 JSON 답 글만 바꾼다(그 밖은 그대로 돌려준다)."""
    if response.mimetype != "application/json" or reply_lang() != EN:
        return response
    body = response.get_json(silent=True)
    if reply_body(body, EN):
        response.set_data(json.dumps(body, ensure_ascii=False))
    return response


def register(*blueprints: Any) -> None:
    """Blueprint 마다 응답 뒤 고리를 단다(그 Blueprint 의 라우트 응답에만 걸린다)."""
    for bp in blueprints:
        bp.after_request(localize_response)


__all__ = ["PC_POINTER", "localize_response", "register", "reply_lang"]
