"""그날 시공하는 제품 줄을 만든다."""

from __future__ import annotations

from typing import Any, Callable, Optional

from foms.areas.ship_assign.service.item_load import item_load_map, places_of_load
from foms.areas.ship_assign.service.item_workers import is_split, norm_name
from foms.areas.ship_assign.service.separate_install import KIND_LABELS
from foms.services.erp_template_filters import (
    item_spec_w300_value,
    strip_product_w_filter,
)
from foms.services.orders.drawing_confirm_partial import is_item_cancelled, item_ref


def _img_text(names: list[str], kind_of: Callable[[str], str]) -> str:
    """그림 시공자 칸 글 — "행거 외주팀(외주 시공)"처럼 별도 시공 종류는 글로 붙인다(§8.8)."""
    out = []
    for name in names:
        label = KIND_LABELS.get(kind_of(name), '')
        out.append(f"{name}({label})" if label else name)
    return ', '.join(out)


def build_item_lines(order: Any, view: Any, color_of: Callable[[str], Optional[int]],
                     kind_of: Callable[[str], str]) -> Optional[dict[str, Any]]:
    """그날 줄 하나의 품목 줄 자료 — 그날 품목이 없거나 판정이 안 붙은 줄은 None.

    Args:
        order: 출고 줄(``shipment_visible_items`` 를 붙인 Order).
        view: 그날 판정(``SeparateView`` — ``item_names`` 가 그날 품목과 같은 차례).
        color_of: 이름 → 사람 색 번호(하루치 출고표 색과 같은 값).
        kind_of: 이름 → 별도 시공 종류 열쇠(우리 시공자면 빈 글).

    Returns:
        ``{'lines': [...], 'split', 'per_item', 'json', 'img'}``. ``per_item`` = 이름판이 품목 칸(``item_workers``)으로 저장하는
        줄(그날 품목이 둘 이상 · 그날 안 보이는 살아 있는 품목이 있음 · 이미 나눈 주문 — §2.3-6 "그날 품목과 그 시공자만").
        ``json`` = 이름판 체크 목록 자료 ``[[참조, 제품 이름, 자수, [이름…]], …]``, ``img`` = 그림 시공자 칸 글(품목마다).
    """
    sd = order.structured_data if isinstance(getattr(order, 'structured_data', None), dict) else {}
    day_items = [it for it in (getattr(order, 'shipment_visible_items', None) or []) if isinstance(it, dict)]
    per_names = list(getattr(view, 'item_names', ()) or ()) if view is not None else []
    if not day_items or len(per_names) != len(day_items):
        return None
    raw = sd.get('items') if isinstance(sd.get('items'), list) else []
    position = {id(it): i for i, it in enumerate(raw)}
    keys = [frozenset(norm_name(n) for n in names) for names in per_names]
    loads = item_load_map(sd)  # {참조: (상차지, 만든 공장)} — 쿼리 0
    lines: list[dict[str, Any]] = []
    for k, (item, names) in enumerate(zip(day_items, per_names)):
        name = strip_product_w_filter(str(item.get('product_name') or '').strip()) or '-'
        ref = item_ref(raw, position[id(item)]) if id(item) in position else ''
        load, made = loads.get(ref, (1, 1))
        lines.append({
            'ref': ref,
            'load': load,  # 1 | 2 | 12(두 곳)
            'places': places_of_load(load),
            'made': made,
            'name': name,
            'units': round(float(item_spec_w300_value(item) or 0.0), 1),
            'names': list(names),
            'cont': k > 0 and keys[k] == keys[k - 1],
            'last': k == len(keys) - 1 or keys[k + 1] != keys[k],
            'workers': [{'name': n, 'color_index': color_of(n), 'kind': kind_of(n),
                         'label': KIND_LABELS.get(kind_of(n), '')} for n in names],
        })
    live = sum(1 for it in raw if isinstance(it, dict) and not is_item_cancelled(it))
    return {
        'lines': lines,
        'split': bool(getattr(view, 'split', False)),
        'per_item': len(lines) > 1 or live > len(lines) or is_split(sd),
        'json': [[ln['ref'], ln['name'], ln['units'], ln['names']] for ln in lines],
        'img': [_img_text(ln['names'], kind_of) for ln in lines],
    }


__all__ = ['build_item_lines']
