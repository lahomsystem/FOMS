"""주문 한 건의 작업 시트에 그릴 값을 만든다. 도면 · 규격 · 공정 · 불량 · AS · 공장과 날짜 단추를 한 사전에 모은다."""

from __future__ import annotations

import datetime
import re
from typing import Any

from foms.areas.production_base.service.as_sheet import (
    as_day_fields,
    as_sheet_day,
    as_sheet_fields,
    as_sheet_items,
)
from foms.areas.production_base.service.date_groups import order_date_groups
from foms.areas.production_base.service.date_sheet import date_sheet_view
from foms.areas.production_base.service.drawing_arrival import sheet_wait_view
from foms.areas.production_base.service.drawing_notes_read import attach_sheet_notes
from foms.areas.production_base.service.factory_constants import (
    FACTORY_2,
    factory_label,
)
from foms.areas.production_base.service.factory_home import factory_sheet_view
from foms.areas.production_base.service.factory_scope import (
    other_factory_note,
    steps_factory_note,
    viewer_first,
)
from foms.areas.production_base.service.finish_offer import (
    is_inspect_account,
    steps_all_done,
)
from foms.areas.production_base.service.item_cancel_tag import (
    cancel_names,
    cancel_tag,
    cancelled_after_confirm,
)
from foms.areas.production_base.service.lang import EN, KO
from foms.areas.production_base.service.lang_sheet import localize_sheet
from foms.areas.production_base.service.part_access import (
    can_revert_completed,
    can_write_sheet,
    steps_lock,
)
from foms.areas.production_base.service.part_marks_query import order_marks
from foms.areas.production_base.service.part_progress import (
    complete_block_body,
    complete_ready,
    parts_in_use,
    parts_progress,
    step_api_extras,
)
from foms.areas.production_base.service.production_change_alerts import (
    collect_production_change_alerts,
)
from foms.areas.production_base.service.production_dashboard_display import (
    production_first_item,
    production_material,
    production_product_label,
    production_quest_sales_state,
    production_stage_label_from_stage,
)
from foms.areas.production_base.service.production_home_read_model import (
    PRODUCTION_HOME_STAGE_CODES,
    format_step_at_kst,
    production_home_stage,
    production_home_steps,
)
from foms.areas.production_base.service.sheet_day import apply_sheet_day, items_on_day
from foms.areas.production_base.service.sheet_items import (
    prod_sheet_load_md,
    prod_sheet_spec_rows_view,
    prod_sheet_total_units,
)
from foms.areas.production_base.service.sheet_parts import sheet_part_extras
from foms.areas.production_base.service.sheet_split import attach_split, opening_day
from foms.areas.production_base.service.sheet_step_lines import sheet_step_lines
from foms.areas.production_base.service.ship_dates import due_day, order_ship_dates
from foms.areas.production_base.service.steps import PRODUCTION_WORK_STEP_DEFS
from foms.areas.production_marks.service.drawing_gate import (
    attach_production_drawing_gate,
)
from foms.services.construction.as_visit_drawings import office_as_drawings
from foms.core.clock import get_today_kst
from foms.services.drawing_confirm_cleanup import resolve_final_drawing_files
from foms.services.erp_display import _erp_get_stage, _normalize_date_to_yyyymmdd
from foms.core.order_doc import read_doc
from foms.services.files.list_thumb import list_thumb_url
from foms.services.notifications.drawing_deadline_alert import sheet_alert_line
from foms.areas.production_base.schemas.request_dates import production_split_note
from foms.services.order_hold.access import stops_work
from foms.services.order_hold.work import mark_drawings, work_hold
from foms.services.orders.drawing_confirm_partial import (
    active_items,
    file_item_uids,
    item_ref,
)
from foms.services.orders.drawing_factory import has_second_factory, sheet_factory
from foms.services.orders.drawing_fix import confirm_extras
from foms.services.orders.item_no_drawing import drop_no_drawing
from foms.services.orders.manager_names import manager_label_from_parties
from foms.services.orders.schedule_row_kind import is_as_status
from models import Order, ProductionRun

PROD_SHEET_IMG_EXT = ('.png', '.jpg', '.jpeg', '.webp', '.gif', '.bmp')
_WEEKDAY_KO = '월화수목금토일'


def _small_drawing_url(entry: dict[str, Any], view: str) -> str:
    """작은 줄에 쓰는 320px 그림 주소. 저장소 key 로 만들 수 없으면 원본 주소다."""
    return list_thumb_url(str(entry.get('key') or '')) or view


def _prod_sheet_drawing_thumb(sd: dict[str, Any]) -> dict[str, str] | None:
    """대표로 보일 도면 한 장. 그림 파일을 먼저 고르고, 볼 수 있는 도면이 없으면 None.

    고객 컨펌 완료와 같은 함수(``resolve_final_drawing_files``)로 확정 도면을 읽어 두 곳이 늘 같은 도면을 보인다.
    """
    files = resolve_final_drawing_files(sd)
    ordered = sorted(
        files,
        key=lambda f: 0 if (f.get('filename') or '').lower().endswith(PROD_SHEET_IMG_EXT) else 1,
    )
    for f in ordered:
        view = (f.get('view_url') or '').strip()
        if not view:
            continue
        return {
            'thumb': _small_drawing_url(f, view),
            'view': view,
            'download': (f.get('download_url') or view).strip(),
            'label': f.get('filename') or '도면 전달본',
        }
    return None


def _item_refs(sd: dict[str, Any]) -> dict[str, Any]:
    items = sd.get('items') if isinstance(sd.get('items'), list) else []
    return {item_ref(items, i): it for i, it in enumerate(items) if isinstance(it, dict)}


def _drawing_title(sd: dict[str, Any], refs: dict[str, Any], f: dict[str, Any]) -> str:
    """도면 한 장에 이어진 품목 이름("거실장, 신발장"). 이어진 품목이 없으면 빈 글."""
    return ', '.join(n for n in (str(refs[u].get('product_name') or refs[u].get('name') or '').strip()
                                 for u in file_item_uids(sd, f) if u in refs) if n)


def _rework_pick(sd: dict[str, Any], user: Any) -> dict[str, Any]:
    """[수정 제작]을 눌렀을 때 뜨는 고르기 창의 재료. 이미 읽은 주문만 보고 쿼리하지 않는다.

    확정 도면이 있으면 도면 줄, 없으면 공정(재단 · 조립 · 검수) 줄이다. 그림이 아닌 도면은 ``thumb`` 이 비고, ``fac`` 은 두 공장이 섞인
    주문에만 있다. ``locked`` 는 남의 공장 도면이라 못 고르는 까닭 글이다. 서버 검사(``rework_sheets.read_pick``)와 같은 판정을 써야
    화면에서 고른 것이 거절되지 않는다.
    """
    files = resolve_final_drawing_files(sd)
    if not files:
        return {'kind': 'steps', 'rows': [{'key': key, 'label': label} for key, label in PRODUCTION_WORK_STEP_DEFS]}
    mixed = has_second_factory(sd)
    refs = _item_refs(sd)
    rows: list[dict[str, Any]] = []
    for number, f in enumerate(files, 1):
        factory = sheet_factory(sd, f)
        name = f.get('filename') or '도면'
        view = (f.get('view_url') or '').strip()
        rows.append({
            'key': f['key'], 'no': number, 'title': _drawing_title(sd, refs, f), 'label': name,
            'thumb': _small_drawing_url(f, view) if view and name.lower().endswith(PROD_SHEET_IMG_EXT) else '',
            'fac': factory_label(factory) if mixed else '',
            'locked': '' if can_write_sheet(user, factory) else other_factory_note(factory),
        })
    return {'kind': 'drawings', 'total': len(files), 'rows': rows}


def _prod_sheet_drawing_files(sd: dict[str, Any], user: Any = None) -> list[dict[str, Any]]:
    """확정 도면 전부. 그림이면 ``kind`` 가 'image', PDF 같은 그 밖의 파일이면 'file' 이다.

    두 공장이 섞인 주문은 보는 사람 공장의 도면을 앞에 놓고, 2공장 도면에만 ``fac``("2공장")을 단다. 차례가 바뀌어도 도면
    번호(``no``)는 그대로다.
    """
    out: list[dict[str, Any]] = []
    mixed = has_second_factory(sd)
    refs = _item_refs(sd)
    numbered = [{**f, '_no': n} for n, f in enumerate(resolve_final_drawing_files(sd), 1)]
    for f in (viewer_first(sd, numbered, user) if mixed else numbered):
        view = (f.get('view_url') or '').strip()
        if not view:
            continue
        name = f.get('filename') or '도면'
        item = {
            'no': f['_no'],  # 차례가 바뀌어도 원래 도면 번호
            'key': f['key'],  # 펜 기록을 도면에 잇는 열쇠
            'kind': 'image' if name.lower().endswith(PROD_SHEET_IMG_EXT) else 'file',
            'view': view,  # 큰 그림과 크게 보기에 쓰는 원본
            'thumb': _small_drawing_url(f, view),  # 작은 줄에 쓰는 그림
            'download': (f.get('download_url') or view).strip(),
            'label': name,
            # 그림 위 제목은 파일 이름이 아니라 품목 이름이다. 이어진 품목이 없으면 빈 글
            'title': _drawing_title(sd, refs, f),
        }
        if mixed and sheet_factory(sd, f) == FACTORY_2:
            item['fac'] = factory_label(FACTORY_2)
        out.append(item)
    return out


#: 공정 체크와 불량 기록 시각을 한국 시각 'M/D HH:MM' 으로. 첫 화면의 공정 칸과 같은 함수다.
format_at_kst = format_step_at_kst


def _construction_label(value: Any) -> str:
    norm = _normalize_date_to_yyyymmdd(value)
    if not norm:
        return '미정'
    try:
        d = datetime.datetime.strptime(norm, '%Y-%m-%d').date()
    except (TypeError, ValueError):
        return '미정'
    return f"{d.month}/{d.day} ({_WEEKDAY_KO[d.weekday()]})"


def _worker_names(sd: dict[str, Any]) -> list[str]:
    shipment = sd.get('shipment') if isinstance(sd.get('shipment'), dict) else {}
    names: list[str] = []
    for w in shipment.get('construction_workers') or []:
        name = w.get('name') if isinstance(w, dict) else w
        name = str(name or '').strip()
        if name and name not in names:
            names.append(name)
    return names


def _full_sheet_extras(sd: dict[str, Any], items: list[Any], construction_date: Any, stage_label: str,
                       marks: list[Any], today: datetime.date, user: Any = None) -> dict[str, Any]:
    customer = (sd.get('parties') or {}).get('customer') or {}
    orderer = (sd.get('parties') or {}).get('orderer') or {}
    site = sd.get('site') or {}
    phone = str(customer.get('phone') or '').strip()
    first_item, all_items = production_first_item(sd, drawn_only=True)
    steps = production_home_steps(sd, mark_now=stage_label == '제작중')
    for step in steps:
        step['meta'] = ''
    raw_steps = ((sd.get('production') or {}).get('steps')) if isinstance(sd.get('production'), dict) else None
    if isinstance(raw_steps, list):
        by_key = {str(s.get('key')): s for s in raw_steps if isinstance(s, dict)}
        for step in steps:
            src = by_key.get(step['key'])
            if step['done'] and src:
                step['meta'] = ' · '.join(p for p in (str(src.get('by_name') or '').strip(), format_at_kst(src.get('at'))) if p)
    production = sd.get('production') if isinstance(sd.get('production'), dict) else {}
    defects = production.get('defects') if isinstance(production.get('defects'), list) else []
    latest = defects[-1] if defects and isinstance(defects[-1], dict) else None
    return {
        'phone': phone or '-',
        'orderer_name': str(orderer.get('name') or '').strip(),
        'phone_digits': re.sub(r'\D', '', phone),
        'address': (site.get('address_full') or site.get('address_main') or '-'),
        'measurement_md': prod_sheet_load_md(((sd.get('schedule') or {}).get('measurement') or {}).get('date')),
        'construction_label': _construction_label(construction_date),
        'construction_workers': _worker_names(sd),
        'product_label': production_product_label(all_items or items),
        'material': production_material(first_item),
        'drawing_files': _prod_sheet_drawing_files(sd, user),
        'steps': steps,
        'steps_done': sum(1 for s in steps if s['done']),
        # [제작 완료]를 누를 수 있는지. 제작 완료 API 와 같은 함수이고, 카드를 쓴 주문은 카드 표시로 판정한다
        'complete_ready': complete_ready(sd, marks),
        'final_sheet_count': len(resolve_final_drawing_files(sd)),
        'part_progress': parts_progress(sd, marks),
        # 도면이 있는 주문에서 공정 칸을 못 켜는 까닭. 공정 API 의 거절 글과 같아 화면이 요청하지 않고도 보인다
        'per_sheet_note': step_api_extras(sd, marks).get('per_sheet'),
        # 도면이 있는 주문은 공정 칸 자리에 보기만 하는 줄을 둔다. 도면이 없으면 None 이고 체크 칸을 그대로 쓴다
        'step_lines': sheet_step_lines(sd, marks, today),
        # 공정 칸 옆 진행 글, [제작 완료]가 막힌 까닭, 바뀐 기록에 쓰는 도면 key
        **sheet_part_extras(sd, marks),
        'latest_defect': {
            'reason': str(latest.get('reason') or ''),
            'meta': ' '.join(p for p in (str(latest.get('by_name') or '').strip(), format_at_kst(latest.get('at'))) if p),
        } if latest else None,
    }


def _drawing_wait(db: Any, order: Order, sd: dict[str, Any], today: datetime.date | None, lang: str = KO) -> dict[str, Any] | None:
    """확정 도면이 아직 안 내려온 주문의 도면 칸 글(까닭 · 담당 · 마감). 첫 화면의 '도면·컨펌 기다림'에 들지 않는 주문은 None.

    알림을 보냈다는 줄은 도면 마감 알림 스위치가 켜졌을 때만 기록을 한 번 읽어 채운다.
    """
    raw_stage = _erp_get_stage(order, sd)
    if raw_stage not in PRODUCTION_HOME_STAGE_CODES or production_home_stage(raw_stage, False, [], False)[2] != 'wait':
        return None
    manager = manager_label_from_parties(sd.get('parties')) or '-'
    day = today or get_today_kst()
    # 마감은 첫 화면과 같은 기준 출고일로 센다
    view = sheet_wait_view(sd, due_day((d for d, _k in order_ship_dates(order)), day), manager, day, lang)
    view['alert_line'] = sheet_alert_line(db, order.id)
    return view


def _attach_as(db: Any, order: Order, sd: dict[str, Any], sheet: dict[str, Any], today: datetime.date, *, notes: bool) -> None:
    """AS 주문이면 AS 내용 · AS 도면 · AS 날을 시트에 싣는다. AS 가 아니면 빈 값만 싣는다."""
    # 사무실이 올린 AS 도면은 AS 주문일 때만 읽는다(쿼리 1)
    office_atts = office_as_drawings(db, [order.id]).get(order.id) if is_as_status(order) else None
    sheet.update(as_sheet_fields(order, sd, office_atts))
    as_day = as_sheet_day(order, today)  # 첫 화면의 AS 줄과 같은 날. 없으면 시공일 글을 그대로 둔다
    sheet['as_day_fields'] = as_day_fields(as_day)
    if as_day:
        sheet['construction_label'] = _construction_label(as_day.isoformat())
    if sheet['is_as']:
        # AS 도면은 맨 앞에 두고 보기만 한다. 도면 수 · 공정 · 수정 제작은 처음 도면으로 이미 셌다
        as_items = as_sheet_items(sd, office_atts)
        for item in as_items if notes else ():
            item['note'] = None
        sheet['drawing_files'] = as_items + sheet['drawing_files']


def _day_items_view(sd: dict[str, Any], items: list[Any], groups: list[Any], picked: Any) -> dict[str, Any]:
    """시공일 하나만 볼 때 그날 품목으로 다시 셈한 값(제품 이름 · 만들 것 · 총 자수 · 색상)."""
    mine = items_on_day(sd, items, groups, picked)
    return {
        'total_units_display': prod_sheet_total_units(mine),
        'spec_rows_view': prod_sheet_spec_rows_view(mine),
        'cancelled_rows_view': prod_sheet_spec_rows_view(items_on_day(sd, cancelled_after_confirm(sd), groups, picked)),
        'product_label': production_product_label(mine),
        'material': production_material(mine[0] if mine else None),
    }


def _construction_date(sd: dict[str, Any]) -> Any:
    """주문 자료에 적힌 시공일."""
    return ((sd.get('schedule') or {}).get('construction') or {}).get('date')


def _has_current_run(db: Any, order_id: int) -> bool:
    """제작을 시작한 주문인지."""
    return (
        db.query(ProductionRun.id)
        .filter(ProductionRun.order_id == order_id, ProductionRun.is_current.is_(True))
        .first()
        is not None
    )


def _reason_text(block: dict[str, Any]) -> str:
    """보류 · 수정 제작 까닭. 글이 아니면 빈 글."""
    return (block.get('reason') or '').strip() if isinstance(block.get('reason'), str) else ''


def _base_sheet(order: Order, sd: dict[str, Any], items: list[dict[str, Any]], stage_label: str) -> dict[str, Any]:
    """작은 창과 전체 화면이 함께 쓰는 값."""
    notes_raw = sd.get('notes')
    _prod = sd.get('production') if isinstance(sd.get('production'), dict) else {}
    _hold = _prod.get('hold') if isinstance(_prod.get('hold'), dict) else {}
    _rework = _prod.get('rework') if isinstance(_prod.get('rework'), dict) else {}
    return {
        'id': order.id,
        'customer_name': (((sd.get('parties') or {}).get('customer') or {}).get('name')) or '-',
        'load_md': prod_sheet_load_md(_construction_date(sd)),
        'total_units_display': prod_sheet_total_units(items),
        'spec_rows_view': prod_sheet_spec_rows_view(items),
        'notes_text': notes_raw.strip() if isinstance(notes_raw, str) else '',
        'drawing_thumb': _prod_sheet_drawing_thumb(sd),
        'hold_active': stops_work(sd),
        'hold': work_hold(sd, order.status),  # 막지 않고 알려만 주는 보류. 스위치가 꺼져 있으면 None
        'hold_reason': _reason_text(_hold),
        'rework_active': bool(_rework.get('active')),
        'rework_reason': _reason_text(_rework),
        'rework_count': int(_rework.get('count') or 0),
        # 확정 뒤 취소한 품목. 머리에 '화장대 취소' 표를 달고 '만들 것'에는 줄을 그어 남긴다. 총 자수에는 넣지 않는다
        'item_cancel_tag': cancel_tag(cancel_names(sd)),
        'cancelled_rows_view': prod_sheet_spec_rows_view(cancelled_after_confirm(sd)),
        'hold_history': _prod.get('hold_history') if isinstance(_prod.get('hold_history'), list) else [],
        'stage': stage_label,
        'is_sales_approved': bool(production_quest_sales_state(sd, stage_label, order.erp_stage_code)[0]),
        # [제작 완료] 확인 창에 더하는 한 줄. 서로 다른 시공일이 둘 이상일 때만 글이 있다
        'production_split_note': production_split_note(sd),
    }


def _attach_changes(db: Any, order: Order, user: Any, sheet: dict[str, Any]) -> None:
    """바뀐 것을 단다. 아직 확인하지 않은 것과 전체를 따로 둔다."""
    found = collect_production_change_alerts(db, [order], user.id if user else None).get(order.id) or {"alerts": [], "history": []}
    sheet['change_alerts'] = found['alerts']
    sheet['has_changes'] = bool(found['alerts'])
    sheet['change_history'] = found['history']
    sheet['has_change_history'] = bool(found['history'])


def _attach_day(order: Order, sd: dict[str, Any], items: list[dict[str, Any]], sheet: dict[str, Any], marks: list[Any],
                user: Any, day: Any) -> None:
    """공장 줄을 달고, 날짜를 나눈 주문이면 고른 날의 도면과 품목만 남긴다."""
    stage_label = sheet['stage']
    # 두 공장이 섞인 주문만 공장 줄과 공장 단추를 둔다. 한 공장 주문은 None
    sheet['factory_sheet'] = factory_sheet_view(sd, marks, user, stage_label=stage_label)
    groups = order_date_groups(order, sd)
    sheet['day_pick'] = apply_sheet_day(sheet, groups, opening_day(order, groups, day))  # 고른 날이 없으면 None
    sheet['head_day'] = sheet['day_pick'].day if sheet['day_pick'] else None  # 머리에 적을 시공일
    attach_split(sheet, order, sd, marks, groups)
    if sheet['head_day']:
        sheet['construction_label'] = _construction_label(sheet['head_day'])
    if sheet['day_pick']:
        sheet.update(_day_items_view(sd, items, groups, sheet['day_pick']))
    sheet['date_sheet'] = date_sheet_view(sd, marks, user, stage_label=stage_label, groups=groups)  # 날짜별 완료 단추. 날짜를 나누지 않은 주문은 None


def _attach_buttons(sd: dict[str, Any], sheet: dict[str, Any], marks: list[Any], user: Any) -> None:
    """보는 사람이 누를 수 있는 단추와 그 확인 창에 쓰는 값을 단다."""
    # 공정 칸을 못 쓰는 계정이거나 도면이 모두 남의 공장이면 읽기 전용으로 두고 까닭을 적는다. 공정 API 의 거절과 같은 판정이다
    lock = steps_lock(user)
    note = lock.message if lock else steps_factory_note(user, sd)
    # can_revert: 주문 전체를 바꾸는 단추는 반장 · 관리자에게만 그린다. [완료 취소] · [수정 제작] API 의 거절과 같은 함수다
    sheet.update(steps_locked=bool(note), steps_locked_note=note or '', can_revert=can_revert_completed(user))
    # 검수 계정에게는 재단 · 조립 · 검수가 모두 끝난 주문에서만 [제작 완료]와 자기 공장의 완료 단추를 더 그린다
    sheet.update(can_finish=is_inspect_account(user), steps_all_done=steps_all_done(sd, marks))
    # 도면을 골라 수정 제작 중이면 카드 표시가 모두 미정이어도 카드를 쓴 주문으로 본다
    if not sheet['uses_cards'] and parts_in_use(sd, marks):
        sheet.update(uses_cards=True, complete_why=(complete_block_body(sd, marks) or {}).get('message', ''))
    # 고르기 창은 [수정 제작] 단추가 보이는 화면에만 필요하다
    sheet['rework_pick'] = _rework_pick(sd, user) if sheet['can_revert'] and sheet['stage'] == '제작완료' else None
    # 고치는 중이라 막힌 도면이 있을 때만 확인 창에 더할 값이 있다. 없으면 None
    sheet['fix_confirm'] = confirm_extras(sd).get('fix')


def build_production_sheet_view(db: Any, order: Order, user: Any, *, full: bool = False,
                                today: datetime.date | None = None, notes: bool = False, lang: str = KO,
                                day: Any = None) -> dict[str, Any]:
    """작업 시트에 그릴 값을 만든다. 기본 쿼리는 지금 제작 기록 · 도면 확인 · 변경 알림이고, ``full`` 이면 카드 표시도 읽는다.

    Args:
        db: 세션.
        order: 이미 읽은 주문.
        user: 보는 사람. 변경 알림을 확인했는지와 단추 권한을 가른다.
        full: 전체 화면 시트에만 쓰는 값(전화 · 주소 · 도면 전부 · 공정 · 불량 · 단추)을 더한다.
        today: 한국 오늘 날짜. 시험에서 넣고, 없으면 ``get_today_kst()`` 다.
        notes: ``full`` 일 때 도면마다 펜 기록을 단다. 기록을 먼저 보기로 한 사람은 큰 그림도 기록이 합쳐진 것으로 바뀐다.
        lang: ``'en'`` 이면 화면 글을 영어로 바꾼다.
        day: ``full`` 일 때 볼 시공일(주소 ``?day=``). 날짜를 나눈 주문이면 그날 도면만 남긴다. ``all`` 이면 전부, 없으면
            시공이 안 끝난 첫 차수다.
    """
    sd = read_doc(order.structured_data)
    items = drop_no_drawing(active_items(sd))  # 취소한 품목과 "도면 없음" 품목은 만들지 않으니 뺀다
    stage_label = production_stage_label_from_stage(order.erp_stage_code, _has_current_run(db, order.id)) or '기타'
    sheet = _base_sheet(order, sd, items, stage_label)
    attach_production_drawing_gate(db, [sheet], {order.id: order})
    _attach_changes(db, order, user, sheet)
    if full:
        marks = order_marks(db, order.id)
        sheet.update(_full_sheet_extras(sd, items, _construction_date(sd), stage_label, marks, today or get_today_kst(), user))
        mark_drawings(sheet['drawing_files'], sheet['hold'], sd)
        if notes:
            attach_sheet_notes(db, order, user, sheet['drawing_files'])
        _attach_as(db, order, sd, sheet, today or get_today_kst(), notes=notes)
        _attach_day(order, sd, items, sheet, marks, user, day)
        _attach_buttons(sd, sheet, marks, user)
        sheet['dw_wait'] = _drawing_wait(db, order, sd, today, lang)  # 도면이 안 내려온 주문의 도면 칸 글
    if lang == EN:
        localize_sheet(sheet, sd)
    return sheet
