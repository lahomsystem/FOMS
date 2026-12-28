"""AS 기준 일정 알림 띠: 옛 띠와 새 띠에 같은 값을 넣으면 같은 화면이 나온다. 다른 것은 싣는 스크립트 파일 하나뿐이다."""
from __future__ import annotations

import re

import pytest
from flask import render_template_string

OLD, NEW = "orders/partials/as_drift_banner.html", "order_edit/panels/as_drift_banner.html"
DRAW = "{%% from '%s' import render_as_schedule_drift_banner %%}{{ render_as_schedule_drift_banner(drift, 31) }}"
VALUES = {"ref_label": "홍길동 <b>", "ref_date_md": "8/11", "ref_current_date_md": "8/12", "ref_current_date": "2026-08-12"}


def _draw(app, template: str, state: str) -> str:
    drift = {**VALUES, "state": state} if state else None
    with app.test_request_context("/"):
        html = render_template_string(DRAW % template, drift=drift)
    return re.sub(r"\?v=[^\"]*", "", html)


@pytest.mark.parametrize("state", ["", "none", "linked", "acked", "ref_moved", "both_moved", "ref_gone"])
def test_banner_draws_the_same(app, state):
    old, new = _draw(app, OLD, state), _draw(app, NEW, state)
    assert old.replace("js/orders/as-drift-banner.js", "dist/order-edit-as-drift.js") == new
    assert ("order-edit-as-drift.js" in new) == (state in ("ref_moved", "both_moved", "ref_gone"))
