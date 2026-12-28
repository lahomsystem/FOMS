"""제품별 시공자 화면 자료 — 그날 줄 하나의 품목 줄(PC 표 · 태블릿 표 · 이름판 · 그림이 같이 읽는다).

설계서 ``docs/specs/2026-12-04-per-item-installer_SPEC.md`` §8.1(PC 품목 줄 칸) · §8.2(이름판 체크 목록 자료 ``data-items``) ·
§8.3(태블릿 펼침) · §8.8(그림 ``data-ship-img-items``). 이름은 판정이 이미 읽은 그날 품목 이름(``SeparateView.item_names``)을 그대로
쓴다 — 여기서 다시 셈하지 않는다. 순수 함수(쿼리 0), 부르는 곳 = ``tablet_day_sheet.build_tablet_day_sheet``(출고 화면만).

줄마다 칸:

- ``ref`` 품목 참조(uid 또는 ``idx:<자리>`` — 저장 API 가 받는 값), ``name`` 제품 이름(화면 글), ``units`` 자수, ``names`` 시공자 이름.
- ``load`` 상차지(1 · 2), ``made`` 만든 공장(1 · 2) — 제품별 상차지(``item_load``). 참조를 못 찾은 줄은 둘 다 1.
- ``cont`` 바로 위 품목과 사람이 같다(위 칸과 한 칸처럼 보이는 칸 — §2.3-2 '합쳐 보이던 아래 품목 칸'). ``last`` 아래 품목과 다르다.
- ``workers`` 이름마다 ``{name, color_index, kind, label}`` — ``kind`` 는 별도 시공 종류 열쇠 · ``label`` 은 배지 글(우리 시공자는 빈 글).
"""
from __future__ import annotations

from typing import Any, Callable, Optional

from foms.services.erp_template_filters import item_spec_w300_value, strip_product_w_filter
from foms.services.orders.drawing_confirm_partial import is_item_cancelled, item_ref
from foms.services.shipment.item_load import item_load_map, places_of_load
from foms.services.shipment.item_workers import is_split, norm_name
from foms.services.shipment.separate_install import KIND_LABELS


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
