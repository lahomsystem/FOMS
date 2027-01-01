"""네이버 정산 탭과 요약 탭의 정산 띠, 회계 프로그램에 넣을 CSV 를 내주는 주소."""

from __future__ import annotations

import datetime
from typing import Any

from flask import Response, request, stream_with_context

from foms.areas.settlement.queries.channel import Span
from foms.areas.settlement.queries.channel_export import effective_basis
from foms.areas.settlement.routes.access import refuse_reader, refused_by_rule
from foms.areas.settlement.schemas import NAVER_CHANNEL
from foms.areas.settlement.service.channel.columns import (
    BASES,
    DEFAULT_BASIS,
    DEFAULT_GRANULARITY,
    DEFAULT_LEDGER,
    DEFAULT_PER_PAGE,
)
from foms.areas.settlement.service.channel.dashboard import build_channel_dashboard
from foms.areas.settlement.service.channel.export import (
    export_filename,
    iter_csv_lines,
    normalize_kind,
)
from foms.areas.settlement.service.channel.strip import build_channel_strip
from foms.core.answers import done
from foms.core.auth import current_user, log_access, login_required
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


def _channel_arg() -> str:
    """어느 판매 채널의 자료인지 읽는다."""
    channel = _text_arg("channel", _CHANNELS[0]).upper()
    if channel not in _CHANNELS:
        raise ValueError(f"channel 은 {'|'.join(_CHANNELS)} 중 하나여야 합니다: {channel!r}")
    return channel


def _basis_arg() -> str:
    """기간을 어느 날짜로 잴지 읽는다."""
    basis = _text_arg("basis", DEFAULT_BASIS)
    if basis not in BASES:
        raise ValueError(f"basis 는 {'|'.join(BASES)} 중 하나여야 합니다: {basis!r}")
    return basis


def _span_args(channel: str, today: datetime.date) -> Span:
    """기간을 읽는다. 적지 않은 날은 오늘 앞뒤로 정해 둔 만큼 잡는다."""
    date_from = _day_arg("from", today - datetime.timedelta(days=_DAYS_BACK))
    return Span(channel, date_from, _day_arg("to", today + datetime.timedelta(days=_DAYS_AHEAD)))


def _read_view(today: datetime.date) -> dict[str, Any]:
    """주소에 적힌 대로 탭 전체나 띠 한 줄을 만든다."""
    view, span = _view_arg(), _span_args(_channel_arg(), today)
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
        return refused_by_rule(exc)
    # 구매자 이름이 실려 있으므로 브라우저와 서비스 워커가 담아 두지 못하게 한다.
    response.headers["Cache-Control"] = "no-store"
    return response


def _log_export(kind: str, basis: str, span: Span, filters: dict[str, str], filename: str) -> None:
    """누가 어떤 조건으로 어느 파일을 받아 갔는지 남긴다. 기준일은 파일에 실제로 쓰인 것을 적는다."""
    log_access(
        "네이버 정산 CSV 내보내기",
        getattr(current_user(), "id", None),
        action="NAVER_SETTLE_EXPORT_CSV",
        target_type="naver_settle_export",
        detail={
            "kind": kind,
            "channel": span.channel,
            "from": span.date_from.isoformat(),
            "to": span.date_to.isoformat(),
            "basis": effective_basis(kind, basis),
            "type": filters["type"] or None,
            "q": filters["q"] or None,
            "filename": filename,
        },
    )


@login_required
def settlement_channel_export() -> Response | tuple[Response, int]:
    """회계 프로그램에 넣을 CSV 를 한 줄씩 내보낸다. 받을 수 없는 요청은 JSON 으로 거절한다."""
    if denied := refuse_reader(current_user()):
        return denied
    try:
        kind, channel, basis = normalize_kind(request.args.get("kind")), _channel_arg(), _basis_arg()
        span = _span_args(channel, get_today_kst())
        filters = {name: _text_arg(name) for name in ("type", "q")}
        lines = iter_csv_lines(get_db(), kind=kind, **span._asdict(), basis=basis, filters=filters)
    except ValueError as exc:
        return refused_by_rule(exc)
    filename = export_filename(
        kind, span.date_from, span.date_to, basis, filters["type"], filters["q"]
    )
    # 내려받다 끊겨도 받아 갔다는 기록이 남게, 줄을 내보내기 전에 남긴다.
    _log_export(kind, basis, span, filters, filename)
    return Response(
        stream_with_context(lines),
        mimetype="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Content-Type-Options": "nosniff",
            # 구매자 이름이 실려 있으므로 브라우저와 서비스 워커가 담아 두지 못하게 한다.
            "Cache-Control": "no-store",
        },
    )


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "settlement_channel_api.api_settlement_channel": settlement_channel,
    "settlement_channel_api.api_settlement_channel_export_csv": settlement_channel_export,
}
