"""저장 뒤 화면에 끼울 조각(비용 표시 · 기록 한 줄 · 기록 칸)을 그린다."""

from flask import render_template

from foms.areas.as_visits.service.billing_text import (
    apply_timeline_cell_text,
    as_billing_badge_kind,
    as_billing_state_text,
)
from foms.areas.as_visits.service.log_view import build_as_timeline_view, decorate_entry


def _render_as_billing_badge(billing: dict) -> str:
    """상태 셀 비용 배지 단건 렌더(목록과 동일 매크로) — 판정 변경 응답의 낙관적 교체용."""

    return render_template(
        "cs/partials/as_billing_badge_partial.html", kind=as_billing_badge_kind(billing)
    ).strip()


def _as_billing_state_text(billing: dict) -> str:
    """타임라인 헤더의 현재 판정 표기(서버 렌더와 같은 SSOT를 응답으로 되돌려준다)."""

    return as_billing_state_text(billing)


def _render_as_log_entry(entry: dict) -> str:
    """as_log 항목 1건을 목록과 동일한 매크로로 렌더(낙관적 DOM 삽입용)."""
    return render_template(
        "cs/partials/as_timeline_entry_partial.html", entry=decorate_entry(entry)
    )


def _render_as_timeline_cell(order_id: int, sd: dict) -> str:
    """PC 요약 셀 재렌더(목록과 동일 매크로) — 기록 삭제 응답의 셀 교체용.

    클라가 증분으로 계산하면 방금 지운 기록의 본문이 '최근 1줄'에 그대로 남는다
    (남은 기록 목록을 클라가 갖고 있지 않다). 서버가 다시 그려 통째로 바꾼다.
    """

    view = build_as_timeline_view(sd)
    apply_timeline_cell_text(view)
    return render_template(
        "cs/partials/as_timeline_cell_partial.html", order_id=order_id, view=view
    ).strip()
