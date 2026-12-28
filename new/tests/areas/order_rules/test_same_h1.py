"""여러 화면이 함께 쓰는 주문 조각이 옛 조각과 글자 하나까지 같은 HTML 을 그리는지."""

from __future__ import annotations

from itertools import product
from types import SimpleNamespace
from typing import Any

import pytest
from flask import render_template, render_template_string

from foms.core.company import current_company

OLD = "orders/partials/"
OLD_STATUS = "partials/shared/status_select_options.html"
NEW = "order_rules/shared/"
STATUS = {"RECEIVED": "주문접수", "MEASURE": "실측", "COMPLETED": "완료", "AS": "AS", "AS_RECEIVED": "AS 접수"}
CODES = [None, "", "RECEIVED", "MEASURE", "COMPLETED", "AS", "AS_RECEIVED", "AS_COMPLETED", "DELETED", "모르는 값"]


def _role(name: str | None) -> dict[str, Any]:
    return {"current_user": SimpleNamespace(role=name) if name else None}


def _proposal(**changed: Any) -> dict[str, Any]:
    whole = {
        "id": 7, "label": "실측 날짜", "agent_label": "일정", "after": "<12월 3일>", "can_decide": True,
        "needs_input": False, "notice": "실측 날짜가 바뀌었습니다", "base_version": 3, "order_href": "/edit/1",
        "inbox_href": "/erp/inbox?id=7", "reject_codes": [("wrong", "값이 틀림"), ("later", "나중에")],
    }
    return {"graft_proposal": {**whole, **changed}}


def _risk() -> dict[str, Any]:
    names = ("tone", "key", "back_href", "icon", "title", "count", "defect", "cta")
    return {"risk_frame": {name: f"<{name}>" for name in names}}


SCREENS = [
    ("erp_stage_override_modal.html", [_role(name) for name in ("ADMIN", "MANAGER", "STAFF", None)]),
    ("draft_resume_bar.html", [{}, {"draft_resume_count": 0}, {"draft_resume_count": 3}]),
    ("call_log_sheet.html", [{}]),
    ("risk_frame.html", [_risk()]),
    ("tablet_sheet_ai_proposal.html", [
        _proposal(), _proposal(can_decide=False), _proposal(needs_input=True),
        _proposal(after="", notice="", base_version=None, reject_codes=[]),
    ]),
]


@pytest.mark.parametrize(("name", "cases"), SCREENS, ids=[name for name, _ in SCREENS])
def test_included_parts_draw_the_same(app, name, cases):
    with app.test_request_context("/"):
        for values in cases:
            old = render_template(OLD + name, **values)
            assert old.strip()
            assert render_template(NEW + name, **values) == old


def test_deposit_coin_draws_the_same(app):
    brand = current_company().brand_label
    seen = set()
    with app.test_request_context("/"):
        for deposit, confirmed, orderer in product(
            (None, 0, "", "300,000", 100000, 123457, {"amount": 50000}),
            (None, False, True, "true"), (None, "", brand, f" {brand} ", "다른 발주사"),
        ):
            values = {"deposit": deposit, "deposit_confirmed": confirmed, "orderer_name": orderer}
            old = render_template(OLD + "deposit_coin_badge.html", **values)
            assert render_template(NEW + "deposit_coin_badge.html", brand_label=brand, **values) == old
            seen.add(old.strip())
    assert len(seen) == 4  # 안 그림 · 확인됨 · 우리 브랜드 힌트 · 미확인


def _same_macro(names: str, call: str, old: str, new: str, **values: Any) -> str:
    source = "{%% from '%s' import %s with context %%}{{ %s }}"
    drawn = [render_template_string(source % (path, names, call), **values) for path in (old, new)]
    assert drawn[1] == drawn[0]
    return drawn[0]


def test_sort_header_draws_the_same(app):
    seen = set()
    filters = [None, {}] + [
        {"sort": sort, "dir": way, "stage": "MEASURE", "q": "가 나", "page": 4}
        for sort, way in product(("measure_date", "latest"), ("asc", "desc", ""))
    ]
    calls = (
        "erp_sort_header('measure_date', '실측일')",
        "erp_sort_header('measure_date', '실측일', endpoint='order_pages.index', keep_keys=['q'])",
    )
    with app.test_request_context("/"):
        for chosen, call in product(filters, calls):
            values = {} if chosen is None else {"filters": chosen}
            name = "sort_header_macro.html"
            seen.add(_same_macro("erp_sort_header", call, OLD + name, NEW + name, **values))
    assert len(seen) >= 6


def _cta(**changed: Any) -> dict[str, Any]:
    whole = {
        "visible": True, "enabled": True, "endpoint": "cs_complete", "label": "완료", "confirm": "완료할까요?",
        "blocked_reason": "", "blocked_href": "",
    }
    return {**whole, **changed}


CTAS = [
    None, _cta(), _cta(endpoint="field_update"), _cta(visible=False),
    _cta(enabled=False, blocked_reason="승인 전입니다"),
    _cta(enabled=False, blocked_reason="보류 중입니다", blocked_href="/edit/1"),
    _cta(enabled=False, blocked_reason="보류", blocked_href="/edit/1", blocked_link_label="보류 풀러 가기"),
]
MACROS = [
    ("assignable_status_options", "status_map, code", [{}, {"STATUS": STATUS}]),
    ("complete_order_control", "31, code, cta", [{"cta": cta} for cta in CTAS]),
    ("complete_order_control", "31, code", [{}]),
    ("as_complete_control", "31, code, '2026-01-02'", [{}]),
    ("board_status_badge", "code, 'hold'", [{}]),
    ("drawing_transfer_control", "31, cta", [{"cta": cta} for cta in CTAS]),
    ("drawing_workbench_link", "31, ids", [{"ids": None}, {"ids": [31]}, {"ids": [5]}]),
]


@pytest.mark.parametrize(("name", "given", "cases"), MACROS, ids=[f"{row[0]}-{len(row[2])}" for row in MACROS])
def test_status_controls_draw_the_same(app, name, given, cases):
    drawn = []
    with app.test_request_context("/"):
        for code, values in product(CODES, cases):
            values = {"status_map": {"RECEIVED": "주문접수", "MEASURE": "실측"}, "code": code, **values}
            drawn.append(_same_macro(name, f"{name}({given})", OLD_STATUS, f"{NEW}status_select_options.html", **values))
    assert any(text.strip() for text in drawn)
