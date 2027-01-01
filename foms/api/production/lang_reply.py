"""생산 API 의 안내 · 거절 글을 누른 계정의 언어로(설계서 ``docs/specs/2026-12-03-production-english_SPEC.md`` §4-3).

``register(bp)`` 한 줄로 Blueprint 응답 뒤에 건다 — JSON 응답 몸의 ``error`` · ``message`` · ``data.message`` 가 서버가 만든 한글 문장이면
:func:`foms.services.production.lang_reply.reply_body` 가 문장째 영어로 바꾼다(표에 없는 글은 그대로 한글).

* 언어 = 누른 계정의 생산 화면 언어(:func:`~foms.services.production.lang.user_lang` — 스위치 꺼짐이면 늘 한글). 태블릿 · PC(마우스)가
  같다(사장님 답 257 "PC 생산 화면도" — ``bind_production_lang`` 과 같은 판정).
* 한글이면 응답을 열어 보지도 않는다(바이트 그대로 · 쿼리 0 — 로그인한 계정 행은 이미 읽혀 있다).
* 저장되는 글(감사 · 바뀐 기록 · 알림)은 응답 몸이 아니라 손대지 않는다.
"""

from __future__ import annotations

import json
from typing import Any

from flask import g, has_request_context

from foms.services.production.lang import EN, KO, user_lang
from foms.services.production.lang_reply import reply_body, reply_text

#: 뜻밖에 실패했을 때의 글(생산 화면 말투).
_FAILED = "처리하지 못했어요. 잠시 뒤 다시 눌러 주세요."


def reply_lang() -> str:
    """이 요청의 답 언어 — 누른 계정 언어(태블릿 · PC 같다), 요청 밖은 한글."""
    if not has_request_context():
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


def _choose_failure_words() -> None:
    """뜻밖에 실패하면 공통 처리(:mod:`foms.platform.http`)가 내보낼 글을 누른 계정의 언어로 정해 둔다.

    실패한 뒤에는 계정 행을 다시 읽지 못할 수 있어 요청을 받을 때 정한다.
    """
    g.failure_words = reply_text(_FAILED, reply_lang())


def register_failure_words(*blueprints: Any) -> None:
    """뜻밖에 실패했을 때의 글만 생산 화면 말투로 한다(그 Blueprint 의 라우트에만 걸린다)."""
    for bp in blueprints:
        bp.before_request(_choose_failure_words)


def register(*blueprints: Any) -> None:
    """Blueprint 마다 응답 뒤 고리를 단다(그 Blueprint 의 라우트 응답에만 걸린다). 실패했을 때의 글도 함께 정한다."""
    register_failure_words(*blueprints)
    for bp in blueprints:
        bp.after_request(localize_response)


__all__ = ["localize_response", "register", "register_failure_words", "reply_lang"]
