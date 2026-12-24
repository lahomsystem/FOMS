"""네이버 정산 탭과 요약 탭의 정산 띠를 내주는 주소."""

from __future__ import annotations

import datetime
from typing import Any

from flask import Response, request

from foms.areas.settlement.queries.channel import Span
from foms.areas.settlement.routes.access import refuse_reader
from foms.areas.settlement.schemas import NAVER_CHANNEL
from foms.areas.settlement.service.channel.columns import (
    DEFAULT_BASIS,
    DEFAULT_GRANULARITY,
    DEFAULT_LEDGER,
    DEFAULT_PER_PAGE,
)
from foms.areas.settlement.service.channel.dashboard import build_channel_dashboard
from foms.areas.settlement.service.channel.strip import build_channel_strip
from foms.core.answers import done, refused
from foms.core.auth import current_user, login_required
from foms.core.clock import get_today_kst
from foms.core.db import get_db

__all__ = ["FULL_VIEW", "NEW_VIEWS", "STRIP_VIEW"]

#: 탭 한 화면 전체와 요약 탭의 띠 한 줄. 띠는 읽는 것이 훨씬 적다.
FULL_VIEW, STRIP_VIEW = "full", "strip"

_VIEWS = (FULL_VIEW, STRIP_VIEW)
_CHANNELS = (NAVER_CHANNEL,)

#: 기간을 고르지 않았을 때 보여 줄 앞뒤 일수. 정산 예정일은 앞날로도 잡히므로 뒤쪽도 연다.
_DAYS_BACK, _DAYS_AHEAD = 30, 14


def _text_arg(name: str, default: str = "") -> str:
    """주소에 적힌 값에서 앞뒤 빈칸을 뗀다. 비었으면 기본값이다."""
    return request.args.get(name, "").strip() or default


def _day_arg(name: str, default: datetime.date) -> datetime.date:
    """주소에 적힌 날짜를 읽는다. 날짜가 아니면 화면에 보일 까닭을 담아 ValueError 를 낸다."""
    text = _text_arg(name)
    if not text:
        return default
    try:
        return datetime.date.fromisoformat(text[:10])
    except ValueError:
        raise ValueError(f"{name} 는 2026-09-02 형식의 날짜여야 합니다: {text!r}") from None


def _view_arg() -> str:
    """탭 전체와 띠 가운데 무엇을 달라고 했는지 읽는다."""
    view = _text_arg("view", FULL_VIEW).lower()
    if view not in _VIEWS:
        raise ValueError(
            f"view 는 {'|'.join(_VIEWS)} 중 하나여야 합니다: {request.args.get('view')!r}"
        )
    return view


def _span_args(today: datetime.date) -> Span:
    """채널과 기간을 읽는다."""
    channel = _text_arg("channel", _CHANNELS[0]).upper()
    if channel not in _CHANNELS:
        raise ValueError(f"channel 은 {'|'.join(_CHANNELS)} 중 하나여야 합니다: {channel!r}")
    date_from = _day_arg("from", today - datetime.timedelta(days=_DAYS_BACK))
    return Span(channel, date_from, _day_arg("to", today + datetime.timedelta(days=_DAYS_AHEAD)))


def _read_view(today: datetime.date) -> dict[str, Any]:
    """주소에 적힌 대로 탭 전체나 띠 한 줄을 만든다."""
    view, span = _view_arg(), _span_args(today)
    if view == STRIP_VIEW:
        return build_channel_strip(get_db(), **span._asdict(), today=today)
    return build_channel_dashboard(
        get_db(),
        **span._asdict(),
        basis=_text_arg("basis", DEFAULT_BASIS),
        granularity=_text_arg("granularity", DEFAULT_GRANULARITY),
        ledger=_text_arg("ledger", DEFAULT_LEDGER),
        page=request.args.get("page", type=int) or 1,
        per_page=request.args.get("per_page", type=int) or DEFAULT_PER_PAGE,
        filters={name: request.args.get(name, "") for name in ("type", "q")},
        today=today,
    )


@login_required
def settlement_channel() -> Response | tuple[Response, int]:
    """네이버 정산 탭 한 화면을 준다. `view=strip` 이면 요약 탭에 놓을 띠 한 줄만 준다."""
    if denied := refuse_reader(current_user()):
        return denied
    try:
        response = done(_read_view(get_today_kst()))
    except ValueError as exc:
        return refused(str(exc), 400)
    # 구매자 이름이 실려 있으므로 브라우저와 서비스 워커가 담아 두지 못하게 한다.
    response.headers["Cache-Control"] = "no-store"
    return response


#: endpoint 이름 → 새 view.
NEW_VIEWS = {"settlement_channel_api.api_settlement_channel": settlement_channel}
