"""도면 작업실 목록의 생산 넘김 배지 두 개 — 값 판정(양성 · 음성 대조군) + 두 목록 · 글꼴 · 핀 계약(2026-12-15)."""
from __future__ import annotations

import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from foms.services.auth.partner_scope import PARTNER_SOURCE_MARKER
from foms.web.drawing.workbench_handover_badge import handover_badge_fields

ROOT = Path(__file__).resolve().parents[2]


def _sd(*, status="CONFIRMED", final=("a", "b"), current=("a", "b"), **extra) -> dict:
    sd = {
        "drawing_status": status,
        "drawing_current_files": [{"key": k, "filename": k} for k in current],
        "drawing_transfer_history": (
            [{"action": "TRANSFER", "final_upload": True, "files": [{"key": k} for k in final]}] if final else []
        ),
    }
    sd.update(extra)
    return sd


def _order(partner_org_id=None):
    return SimpleNamespace(partner_org_id=partner_org_id, structured_data={})


def test_ready_badge_when_all_final_uploaded():
    out = handover_badge_fields(_order(), _sd(), "CONFIRM")
    assert out == {"handover_badge": "ready", "handover_badge_label": "생산 넘김 준비됨"}


def test_waiting_badge_when_some_or_none_uploaded():
    assert handover_badge_fields(_order(), _sd(final=("a",)), "CONFIRM")["handover_badge"] == "waiting"
    out = handover_badge_fields(_order(), _sd(final=()), "CONFIRM")
    assert out == {"handover_badge": "waiting", "handover_badge_label": "최종 도면 기다림"}


@pytest.mark.parametrize("stage", ["DRAWING", "PRODUCTION", "CONSTRUCTION", "COMPLETED", ""])
def test_no_badge_on_other_stages(stage):
    assert handover_badge_fields(_order(), _sd(), stage)["handover_badge"] == ""


@pytest.mark.parametrize("status", ["PENDING", "TRANSFERRED", "RETURNED"])
def test_no_badge_when_drawing_not_confirmed(status):
    assert handover_badge_fields(_order(), _sd(status=status), "CONFIRM")["handover_badge"] == ""


def test_no_badge_for_partner_orders():
    assert handover_badge_fields(_order(partner_org_id=7), _sd(), "CONFIRM")["handover_badge"] == ""
    marked = _order()
    marked.structured_data = {"source": PARTNER_SOURCE_MARKER}
    assert handover_badge_fields(marked, _sd(), "CONFIRM")["handover_badge"] == ""


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def test_both_lists_render_badge_and_css_matches_mockup():
    pc = _read("templates/drawing/partials/workbench_dashboard_body.html")
    mobile = _read("templates/drawing/partials/workbench_mobile_queue_card.html")
    for src in (pc, mobile):
        assert "r.handover_badge_label" in src and "dw-handover-badge is-{{ r.handover_badge }}" in src
    assert "handover-badge.css') }}?v=20261215h" in pc
    css = _read("static/css/contexts/drawing/handover-badge.css")
    assert "#ede9fe" in css and "#5b21b6" in css and "#d1fae5" in css and "#065f46" in css
    assert "calc(14px * var(--foms-fs, 1))" in css and "font-weight: 700" in css
    assert not re.search(r"(?<!calc\()\b\d+px\s*;\s*$", "\n".join(l for l in css.splitlines() if "font-size" in l))


# ---- 기본 큐 판정(배지 주문은 컨펌 포함 없이도 든다) ----
from foms.web.drawing.workbench import _row_queue_scope, _workbench_stats  # noqa: E402


def _scope(stage, sd, partner=None, include_confirmed=False):
    o = SimpleNamespace(partner_org_id=partner, structured_data=sd, erp_stage_code=stage)
    return _row_queue_scope(o, sd, include_confirmed, None)[-1]


def _with_stage(sd, stage):
    sd = dict(sd)
    sd["workflow"] = {"stage": stage}
    return sd


def test_badge_orders_stay_in_default_queue():
    assert _scope("CONFIRM", _with_stage(_sd(), "CONFIRM")) is True  # 초록
    assert _scope("CONFIRM", _with_stage(_sd(final=("a",)), "CONFIRM")) is True  # 보라


def test_confirmed_orders_without_badge_stay_out_of_default_queue():
    assert _scope("PRODUCTION", _with_stage(_sd(), "PRODUCTION")) is False
    assert _scope("CONSTRUCTION", _with_stage(_sd(), "CONSTRUCTION")) is False
    assert _scope("CONFIRM", _with_stage(_sd(), "CONFIRM"), partner=7) is False
    assert _scope("CONFIRM", _with_stage(_sd(), "CONFIRM"), include_confirmed=True) is True


def test_total_tile_counts_handover_rows_but_not_other_confirmed():
    rows = [
        {"in_queue": True, "bucket": "CONFIRMED", "handover_badge": "waiting"},
        {"in_queue": True, "bucket": "CONFIRMED", "handover_badge": ""},
        {"in_queue": True, "bucket": "WAITING", "handover_badge": ""},
    ]
    stats = _workbench_stats(rows, {}, 0)
    assert stats["total"] == 2 and stats["WAITING"] == 1
