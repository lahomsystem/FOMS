"""정산을 볼 수 없는 요청을 돌려보낸다."""

from __future__ import annotations

from typing import Any

from flask import Response, request

from foms.core.answers import refused
from foms.core.auth import is_accounting_or_admin
from foms.services.common.partner_order_filter import partner_filter_value
from foms.services.error_logging import words_for_screen

__all__ = ["refuse_other_teams", "refuse_reader", "refused_by_rule"]


def refuse_other_teams(user: Any) -> tuple[Response, int] | None:
    """회계팀이나 관리자가 아니면 거절하는 답을, 맞으면 None 을 준다."""
    if is_accounting_or_admin(user):
        return None
    return refused("정산 대시보드 열람 권한이 없습니다.", 403)


def refused_by_rule(error: ValueError) -> tuple[Response, int]:
    """조회 조건이 맞지 않는 까닭을 400 으로 답한다. 컴퓨터가 낸 글이면 정한 글로 바꾸고 기록에 남긴다."""
    return refused(words_for_screen(error, "정산 자료를 불러오지 못했습니다. 잠시 뒤 다시 해 주세요.", "settlement"), 400)


def refuse_reader(user: Any) -> tuple[Response, int] | None:
    """네이버 정산 자료를 보여 주면 안 되는 요청이면 거절하는 답을, 괜찮으면 None 을 준다.

    네이버 정산은 협력사별로 나눌 수 없어서, 협력사를 골라 둔 채로는 보여 주지 않는다.
    """
    denied = refuse_other_teams(user)
    if denied is None and partner_filter_value(request):
        return refused(
            "네이버 채널 원장은 전체 채널 자료입니다. 협력사 필터를 해제한 뒤 확인해 주세요.", 400
        )
    return denied
