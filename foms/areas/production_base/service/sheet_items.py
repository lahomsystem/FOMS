"""작업 시트의 품목 표에 적을 가로 폭 · 치수 · 총 자수와 날짜 글을 만든다."""

from __future__ import annotations

import datetime
from typing import Any

from foms.areas.production_base.service.production_dashboard_display import (
    _spec_rows_whd,
    _whd_text,
)
from foms.services.erp_display import _normalize_date_to_yyyymmdd
from foms.services.erp_template_filters import eval_spec_width_mm, item_spec_w300_value


def _prod_item_total_w_mm(item: dict[str, Any]) -> float:
    """품목의 가로 폭 합(mm). ``spec_rows`` 가 있으면 줄마다 더하고, 없으면 품목의 규격 글로 셈한다.

    ``item_spec_w300_value`` 와 같은 규칙이고, 300 으로 나누기 전 값이다.
    """
    if not isinstance(item, dict):
        return 0.0
    spec_rows = item.get('spec_rows')
    if spec_rows and isinstance(spec_rows, list):
        total = 0.0
        for row in spec_rows:
            if isinstance(row, dict):
                total += eval_spec_width_mm(row.get('spec_width') or row.get('w') or '')
        return total
    return eval_spec_width_mm(item.get('spec_width') or item.get('spec') or '')


def _prod_item_whd(item: dict[str, Any]) -> str:
    """'만들 것'에 적는 치수 글('W3100 × D500 × H2300'). 칸이 여럿이면 ' / ' 로 잇고, 값이 없는 치수는 뺀다.

    ``spec_rows`` 가 있으면 그것만 읽는다. 글을 만드는 규칙은 ``production_dashboard_display._whd_text`` 에 있다.
    """
    if isinstance(item.get('spec_rows'), list) and item.get('spec_rows'):
        return _spec_rows_whd(item)
    return _whd_text(item)


def _prod_sheet_spec_rows_view(items: list[Any]) -> list[dict[str, Any]]:
    """'만들 것' 표의 줄. ``{label: 품목, w: 가로 mm, whd: 치수 글, qty: 수량}``."""
    view: list[dict[str, Any]] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        w_mm = _prod_item_total_w_mm(item)
        view.append({
            'label': item.get('product_name') or item.get('name') or '품목',
            'w': ('%g' % w_mm) if w_mm else '-',
            'whd': _prod_item_whd(item),
            'qty': item.get('quantity') or item.get('qty') or 1,
        })
    return view


def _prod_sheet_total_units(items: list[Any]) -> str:
    """총 자수. 모든 품목의 가로 폭을 300 으로 나눠 더하고 소수 한 자리로 적는다."""
    total = 0.0
    for item in items:
        total += item_spec_w300_value(item)
    return f"{total:.1f}"


def _prod_sheet_load_md(value: Any) -> str:
    """날짜를 'M/D' 로 적는다. 비었거나 못 읽으면 '-'."""
    norm = _normalize_date_to_yyyymmdd(value)
    if not norm:
        return '-'
    try:
        d = datetime.datetime.strptime(norm, '%Y-%m-%d').date()
    except (TypeError, ValueError):
        return '-'
    return f"{d.month}/{d.day}"
