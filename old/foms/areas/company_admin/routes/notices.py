"""저장한 결과를 화면 위 안내로 띄운다."""

from __future__ import annotations

from flask import flash

from foms.areas.company_admin.service.outcome import Outcome

__all__ = ["show_notices"]


def show_notices(outcome: Outcome) -> None:
    """안내를 적힌 차례대로 띄운다."""
    for notice in outcome.notices:
        flash(notice.text, notice.kind)
