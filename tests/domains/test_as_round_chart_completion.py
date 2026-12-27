"""PC AS 탭 차트 — 기사님이 끝낸 건의 초록 'AS 완료 내역' 블록(DB 없음)."""
from __future__ import annotations

from types import SimpleNamespace

from flask import render_template_string

from tests.domains.test_as_installer_done_service import _done_sd, _sd
from tests.support.as_board_paths import build_as_round_chart_view
from tests.support.as_visits_paths import as_log


def _render(app, view):
    tpl = (
        "{% from 'cs/partials/as_round_chart.html' import render_as_round_chart %}"
        "{{ render_as_round_chart(77, view, true, '유상 확정', 'paid', false, '') }}"
    )
    with app.test_request_context():
        return render_template_string(tpl, view=view)


def test_installer_done_entry_becomes_completion_block_not_round_row():
    sd, entry = _done_sd()
    view = build_as_round_chart_view(sd, today=None)
    assert view["completion"]["id"] == entry["id"]
    assert view["completion"]["by"] == "송기사"
    ids = [e.get("id") for r in view["rounds"] for e in r["entries"]]
    assert entry["id"] not in ids  # 회차 줄에 두 번 나오지 않는다


def test_office_completion_has_no_block():
    sd = _sd()
    as_log.append_completion_log(sd, text="사무실 처리", by="사무실", by_id=1)  # 표시 열쇠 없음
    assert build_as_round_chart_view(sd, today=None)["completion"] is None


def test_reopened_has_no_block():
    sd, _ = _done_sd()
    cycle = sd["as_lifecycle"]["cycles"][0]
    cycle.pop("installer_done_log_id", None)
    assert build_as_round_chart_view(sd, today=None)["completion"] is None


def test_render_green_block_only_when_installer_done(app):
    sd, _ = _done_sd()
    html = _render(app, build_as_round_chart_view(sd, today=None))
    assert 'aria-label="AS 완료 내역"' in html and "as-rchart-done__label" in html
    assert "송기사" in html
    sd2 = _sd()
    as_log.append_completion_log(sd2, text="사무실 처리", by="사무실", by_id=1)
    assert 'aria-label="AS 완료 내역"' not in _render(app, build_as_round_chart_view(sd2, today=None))


def test_dashboard_row_done_by_name_and_control():
    sd, _ = _done_sd()
    row = SimpleNamespace(structured_data=sd)
    from foms.services.orders.as_installer_done import installer_done_entry
    assert (installer_done_entry(row.structured_data) or {}).get("by") == "송기사"
    sd2 = _sd()
    assert (installer_done_entry(sd2) or {}).get("by") is None
