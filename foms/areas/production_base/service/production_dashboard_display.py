"""주문을 생산 목록의 한 줄로 바꾼다(품목 · 규격 · 시공일 · 보류 · 단계 글)."""

from __future__ import annotations

import datetime
from typing import Any

from foms.areas.production_base.service.item_cancel_tag import (
    cancel_names,
    cancel_short,
    cancel_tag,
)
from foms.core.clock import get_today_kst, parse_datetime_utc
from foms.services.erp_display import _erp_alerts, _erp_get_stage, _erp_has_media, _normalize_date_to_yyyymmdd
from foms.core.order_doc import read_doc
from foms.services.erp_mobile_order_display import resolve_manager_phone_for_queue
from foms.services.estimate_service import build_measurement_manager_phone_map
from foms.areas.production_base.schemas.request_dates import production_split_note
from foms.services.order_hold.access import stops_work
from foms.services.order_hold.work import work_hold
from foms.services.orders.drawing_confirm_partial import drop_cancelled
from foms.services.orders.erp_policy_quests import check_quest_approvals_complete
from foms.services.orders.item_no_drawing import drop_no_drawing
from foms.services.orders.manager_names import manager_label_from_parties


def production_first_item(sd: dict[str, Any], drawn_only: bool = False) -> tuple[dict[str, Any] | None, list[Any]]:
    """(첫 품목, 품목 목록)을 준다. 취소한 품목은 생산할 것이 아니므로 뺀다.

    ``drawn_only`` 면 "도면 없음" 품목도 뺀다(공장 카드 · 작업 시트용). 시공 화면과 도면 마감 알림은 빼지 않는다.
    """
    items = drop_cancelled(sd.get('items') or sd.get('products') or sd.get('product_items') or [])
    if drawn_only:
        items = drop_no_drawing(items)
    for it in items:
        if isinstance(it, dict):
            return it, items
    return None, items


def production_product_label(items: list[Any]) -> str:
    """품목 이름을 쉼표로 이은 글."""
    names: list[str] = []
    for it in items:
        if not isinstance(it, dict):
            continue
        nm = it.get('product_name') or it.get('name')
        if isinstance(nm, str) and nm.strip():
            names.append(nm.strip())
    return ', '.join(names)


# 품목과 규격 줄이 같이 쓰는 칸 이름. 작업 시트(production_sheet_view)도 이 규칙을 쓴다
_WHD_KEYS = (('W', ('spec_width', 'w', 'width')), ('D', ('spec_depth', 'd', 'depth')), ('H', ('spec_height', 'h', 'height')))


def whd_text(row: dict[str, Any]) -> str:
    """폭 · 깊이 · 높이를 앞 글자와 함께 이은 글. 값이 없는 축은 뺀다. 품목 자체와 ``spec_rows`` 의 한 줄에 모두 쓴다."""
    parts: list[str] = []
    for axis, keys in _WHD_KEYS:
        for k in keys:
            v = row.get(k)
            text = str(v).strip() if v is not None else ''
            if text and text != '-':
                parts.append(f'{axis}{text}')
                break
    return ' × '.join(parts)


def spec_rows_whd(item: dict[str, Any]) -> str:
    """``spec_rows`` 의 규격을 ' / ' 로 잇는다. 빈 줄은 뺀다."""
    rows = item.get('spec_rows')
    if not isinstance(rows, list):
        return ''
    return ' / '.join(t for t in (whd_text(r) for r in rows if isinstance(r, dict)) if t)


def production_spec_display(item: dict[str, Any] | None) -> str:
    """첫 품목의 규격 글. 품목 칸 → ``spec_rows`` → 규격 원문 차례로 찾는다. 주문 마법사로 만든 주문은 ``spec_rows`` 에만 값이 있다."""
    if not item:
        return ''
    whd = whd_text(item) or spec_rows_whd(item)
    if whd:
        return whd
    spec = item.get('spec')
    return str(spec).strip() if isinstance(spec, str) and spec.strip() else ''


def production_material(item: dict[str, Any] | None) -> str:
    """첫 품목의 색상 · 자재 글."""
    if not item:
        return ''
    for k in ('color', 'material', 'finish'):
        v = item.get(k)
        if isinstance(v, str) and v.strip():
            return v.strip()
    return ''


def _production_construction_dday(construction_date: Any) -> int | None:
    """시공일까지 남은 날 수. 날짜를 못 읽으면 None."""
    norm = _normalize_date_to_yyyymmdd(construction_date)
    if not norm:
        return None
    try:
        target = datetime.datetime.strptime(norm, '%Y-%m-%d').date()
    except (TypeError, ValueError):
        return None
    return (target - get_today_kst()).days


def _production_construction_md(construction_date: Any) -> str | None:
    """시공일의 'M/D'. 날짜를 못 읽으면 None."""
    norm = _normalize_date_to_yyyymmdd(construction_date)
    if not norm:
        return None
    try:
        target = datetime.datetime.strptime(norm, '%Y-%m-%d').date()
    except (TypeError, ValueError):
        return None
    return f'{target.month}/{target.day}'


# 한국은 서머타임이 없어 +9 로 고정해도 맞다
_KST_TZ_OFFSET = datetime.timezone(datetime.timedelta(hours=9))


def _production_hold_days(hold_at: Any) -> int | None:
    """보류한 지 며칠 됐는지 한국 날짜로 센다. 시각이 없거나 못 읽거나 앞날이면 None.

    ``hold_at`` 은 ``sd['production']['hold']['at']`` 의 UTC ISO 글이다.
    """
    dt = parse_datetime_utc(hold_at)  # 못 읽으면 None 을 준다
    if dt is None:
        return None
    hold_date = dt.astimezone(_KST_TZ_OFFSET).date()
    days = (get_today_kst() - hold_date).days
    return days if days >= 0 else None


def production_stage_label_from_stage(stage: str, has_current_run: bool = False) -> str | None:
    """단계 이름을 화면 라벨로 바꾼다. 생산 단계는 지금 회차가 있으면 제작중, 없으면 제작대기다."""
    if stage not in ['고객컨펌', '생산', '시공', 'CONFIRM', 'PRODUCTION', 'CONSTRUCTION']:
        return None
    label = stage
    if stage in ('CONFIRM', '고객컨펌'):
        label = '제작대기'
    if stage in ('PRODUCTION', '생산'):
        label = '제작중' if has_current_run else '제작대기'
    if stage in ('CONSTRUCTION', '시공'):
        label = '제작완료'
    return label


def production_quest_sales_state(
    sd: dict[str, Any], stage_label: str, raw_stage: str | None = None
) -> tuple[bool | None, Any]:
    """제작대기 주문의 영업 승인 상태 ``(approved, quest)``. 제작대기가 아니면 승인된 것으로 본다.

    ``raw_stage`` 가 이미 생산이거나 전에 생산에 들어간 기록이 있으면 승인이 끝난 것이므로 True 다. 제작을 취소하고 돌아온 주문을 다시
    승인받지 않고 시작할 수 있게 하려는 것이다. 그 밖에는 ``erp_policy_quests.check_quest_approvals_complete`` 로 보아 생산 API 와 같은
    답을 낸다.
    """
    if stage_label != '제작대기':
        return True, None
    if raw_stage in ('PRODUCTION', '생산'):
        return True, None
    # 전에 제작에 들어간 적이 있으면 다시 승인받지 않는다
    workflow = sd.get('workflow')
    history = workflow.get('history') if isinstance(workflow, dict) else None
    if isinstance(history, list):
        for entry in history:
            if isinstance(entry, dict) and entry.get('stage') in ('PRODUCTION', '생산'):
                return True, None
    quests = sd.get('quests') or []
    active_quest = next(
        (q for q in quests if isinstance(q, dict) and q.get('stage') in ('CONFIRM', '고객컨펌')),
        None,
    )
    if not active_quest:
        return False, None
    approved = check_quest_approvals_complete(sd, 'CONFIRM')[0]
    return bool(approved), active_quest


def _making_cells(sd: dict[str, Any], status: Any) -> dict[str, Any]:
    """보류 · 수정 제작 · 품목 취소를 적는 칸."""
    _prod = sd.get('production') if isinstance(sd.get('production'), dict) else {}
    _hold = _prod.get('hold') if isinstance(_prod.get('hold'), dict) else {}
    _rework = _prod.get('rework') if isinstance(_prod.get('rework'), dict) else {}
    _hold_history = _prod.get('hold_history') if isinstance(_prod.get('hold_history'), list) else []
    _cancelled = cancel_names(sd)  # 확정 뒤 취소한 품목
    return {
        # hold_days 는 보류가 꺼져 있어도 계산되므로 템플릿은 hold_active 일 때만 읽는다
        'hold_active': stops_work(sd),
        'hold': work_hold(sd, status),  # 막지 않고 알려만 주는 보류. 스위치가 꺼져 있으면 None
        'hold_days': _production_hold_days(_hold.get('at')),
        # 다시 제작한 횟수와 지난 보류 횟수. 완료된 뒤에도 카드 · 시트의 이력 표에 쓴다
        'rework_count': int(_rework.get('count') or 0),
        'rework_active': bool(_rework.get('active')),  # 날짜 줄의 '수정 제작' 표
        # 품목이 취소된 주문의 빨간 표('화장대 취소'). 확인과 상관없이 늘 보인다
        'item_cancel_tag': cancel_tag(_cancelled),
        'item_cancel_short': cancel_short(_cancelled),  # 좁은 칸에는 "취소 1"만 보인다
        'item_cancel_names': _cancelled,
        'hold_history_count': len(_hold_history),
    }


def _enrich_one_production_order(
    o: Any,
    sd: dict[str, Any],
    stage_label: str,
    att_n: int,
    manager_phone_map: dict[str, str] | None = None,
    raw_stage: str | None = None,
) -> dict[str, Any]:
    """주문 하나를 목록 행 dict 로 바꾼다."""
    is_sales_approved, active_quest = production_quest_sales_state(sd, stage_label, raw_stage)
    alerts = _erp_alerts(o, sd, att_n)
    _construction_date = (((sd.get('schedule') or {}).get('construction') or {}).get('date'))
    _first_item, _items = production_first_item(sd, drawn_only=True)  # "도면 없음" 품목은 공장 카드에서 뺀다
    return {
        'id': o.id,
        'is_erp_order': o.is_erp_order,
        'is_self_measurement': getattr(o, 'is_self_measurement', False),
        'structured_data': sd,
        'customer_name': (((sd.get('parties') or {}).get('customer') or {}).get('name')) or '-',
        'address': (((sd.get('site') or {}).get('address_full')) or ((sd.get('site') or {}).get('address_main'))) or '-',
        'stage': stage_label,
        **_making_cells(sd, o.status),
        'alerts': alerts,
        'has_media': _erp_has_media(o, att_n),
        'attachments_count': att_n,
        'orderer_name': (((sd.get('parties') or {}).get('orderer') or {}).get('name') or '').strip() or None,
        'current_quest': active_quest if stage_label == '제작대기' else None,
        'is_sales_approved': is_sales_approved if stage_label == '제작대기' else True,
        'owner_team': 'PRODUCTION',
        'measurement_date': (((sd.get('schedule') or {}).get('measurement') or {}).get('date')),
        'construction_date': _construction_date,
        # [제작 완료] 확인 창의 안내. 시공일이 둘 이상일 때만 글이 있다
        'production_split_note': production_split_note(sd),
        # 태블릿 카드가 읽는 칸
        'v3_product_label': production_product_label(_items),
        'v3_spec_display': production_spec_display(_first_item),
        'v3_material': production_material(_first_item),
        'construction_dday': _production_construction_dday(_construction_date),
        'construction_md': _production_construction_md(_construction_date),
        'manager_name': manager_label_from_parties(sd.get('parties')) or '-',
        'manager_phone': resolve_manager_phone_for_queue(
            sd.get('parties') or {}, order=o, manager_phone_map=manager_phone_map
        ),
        'phone': (((sd.get('parties') or {}).get('customer') or {}).get('phone')) or '-',
    }


def build_production_home_enriched_rows(
    page_rows: list[Any], current_run_ids: set[int] | None = None,
) -> list[dict[str, Any]]:
    """생산 첫 화면의 행 목록을 만든다. 도면 단계 주문도 남기고 행마다 ``raw_stage`` 를 붙인다.

    첫 화면은 첨부 수를 보이지 않으므로 세지 않는다.
    """
    enriched: list[dict[str, Any]] = []
    run_ids = current_run_ids or set()
    manager_phone_map = build_measurement_manager_phone_map()
    for o in page_rows:
        sd = read_doc(o.structured_data)
        raw_stage = _erp_get_stage(o, sd)
        if not raw_stage:
            continue
        stage_label = production_stage_label_from_stage(raw_stage, o.id in run_ids)
        if not stage_label:
            if raw_stage not in ('DRAWING', '도면'):
                continue
            stage_label = '도면'
        row = _enrich_one_production_order(
            o, sd, stage_label, 0, manager_phone_map, raw_stage=raw_stage
        )
        row['raw_stage'] = raw_stage
        enriched.append(row)
    return enriched
