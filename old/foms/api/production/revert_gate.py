"""주문 전체를 옮기는 생산 API 의 반장 · 관리자 문.

처음(사장님 2026-11-28 "파트 계정은 제작 완료 · 보류까지")은 제작 완료한 주문 되돌리기 둘([완료 취소] · [수정 제작])만이었다.
2026-11-29 답 54 "서버도 막기"로 작업 시트에서 숨긴 단추(UI 평가 G10)의 API 도 같은 문을 지난다 — [제작 시작] · [제작 시작 취소] ·
[보류] · [보류 해제] · [제작 완료](이것만 검수 파트 계정도 — 도면 카드 마지막 검수 뒤 "제작 완료할까요?" 길,
:func:`foms.services.production.part_access.can_complete_order`). 공장 완료(``…/production/factory-done``)는 서비스 문이 같은 판정을 본다.

``POST /api/orders/<id>/production/…`` 가 생산 쓰기 문(``_production_steps_edit_required`` — 관리자 + 생산팀) **뒤에** 한 번 더 건다.
판정은 한 곳(:func:`foms.services.production.part_access.can_revert_completed` — PC [완료 처리]와 같은 술어)이고 작업 시트도 같은
함수로 단추를 그릴지 정한다. 거절은 그 길들의 다른 거절과 같은 꼴(``{success, code, message}``)이다 — 주문을 읽기 전에 막아 아무것도
안 바뀐다. API 층은 웹 층을 부르지 않는다(레이어 래칫) — 로그인은 ``g.current_user``.
"""

from __future__ import annotations

from functools import wraps
from typing import Any, Callable, Union

from flask import g, jsonify, request

from foms.services.production.part_access import LEAD_ONLY_STEPS_CODE, can_revert_completed

#: 거절 글 — 한 문장, 또는 요청 몸(JSON)을 받아 글을 고르는 함수([보류] · [보류 해제]처럼 한 길이 두 단추일 때)
Message = Union[str, Callable[[dict], str]]


def lead_or_admin_required(message: Message, *, allow: Callable[[Any], bool] = can_revert_completed
                           ) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """반장 · 관리자만 지나는 데코레이터 — 그 밖(파트 계정 · 파트도 반장도 아닌 생산팀)은 403 ``LEAD_REQUIRED`` + ``message``.

    Args:
        message: 거절 글(해요체 한 문장 — 단추 이름이 든 글) 또는 요청 몸을 받아 그 글을 돌려주는 함수.
        allow: 지나는 사람 판정(기본 :func:`can_revert_completed`, [제작 완료]는 ``can_complete_order``).
    """

    def decorate(f: Callable[..., Any]) -> Callable[..., Any]:
        @wraps(f)
        def wrapped(*args: Any, **kwargs: Any) -> Any:
            if allow(getattr(g, "current_user", None)):
                return f(*args, **kwargs)
            body = request.get_json(silent=True) if callable(message) else None
            text = message(body if isinstance(body, dict) else {}) if callable(message) else message
            return jsonify({"success": False, "code": LEAD_ONLY_STEPS_CODE, "message": text}), 403

        return wrapped

    return decorate


__all__ = ["lead_or_admin_required"]
