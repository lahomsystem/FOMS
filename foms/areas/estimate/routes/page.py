"""견적 계산기 화면의 주소."""
from __future__ import annotations

from flask import render_template

from foms.areas.estimate_catalog.service.for_screens import notes_in_order, options_in_order
from foms.core.auth import login_required


@login_required
def wdcalculator() -> str:
    """견적 계산기 화면. 단가표를 못 읽어도 빈 목록으로 연다."""
    return render_template(
        "wdcalculator/calculator.html", categories=options_in_order(), notes_categories=notes_in_order())


NEW_VIEWS = {"wdcalculator.wdcalculator": wdcalculator}
