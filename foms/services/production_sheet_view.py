"""생산 작업 시트 뷰 모델 — 옆 시트(400px fragment)와 전체 화면 시트가 같이 쓴다(설계서 §12.2, 2026-11-09).

``foms/web/production/dashboard.py`` 에 있던 ``_prod_sheet_*`` 헬퍼를 이름 그대로 옮겼다(그 파일은 500줄
래칫 턱밑). :func:`build_production_sheet_view` 가 옆 시트 키를 만들고, ``full=True`` 면 전체 화면이 더 쓰는
키(전화·주소·일정·시공팀·도면 전체·공정 5줄·최근 불량)를 덧붙인다. 금액 키는 없다(D7).
"""

from __future__ import annotations

import datetime
import re
from typing import Any

from models import Order, ProductionRun
from foms.services.drawing_confirm_cleanup import resolve_final_drawing_files
from foms.services.erp_template_filters import eval_spec_width_mm, item_spec_w300_value
from foms.services.files.list_thumb import list_thumb_url
from foms.services.order_hold.access import stops_work
from foms.services.order_hold.work import mark_drawings, work_hold
from foms.services.orders.construction_dates import production_split_note
from foms.services.orders.drawing_confirm_partial import active_items, file_item_uids, item_ref
from foms.services.orders.item_no_drawing import drop_no_drawing
from foms.services.orders.drawing_factory import has_second_factory, sheet_factory
from foms.services.orders.drawing_fix import confirm_extras
from foms.services.production.factory_constants import FACTORY_2, factory_label
from foms.services.production.date_groups import order_date_groups
from foms.services.production.date_sheet import date_sheet_view
from foms.services.production.sheet_day import apply_sheet_day, items_on_day
from foms.services.production.sheet_split import attach_split, opening_day
from foms.services.production.factory_home import factory_sheet_view
from foms.services.production.item_cancel_tag import cancel_names, cancel_tag, cancelled_after_confirm
from foms.services.production.lang import EN, KO
from foms.services.production.lang_sheet import localize_sheet
from foms.services.production.factory_scope import other_factory_note, steps_factory_note, viewer_first
from foms.services.production.finish_offer import is_inspect_account, steps_all_done
from foms.services.production_change_alerts import collect_production_change_alerts
from foms.services.production_dashboard_display import (
    _ensure_dict,
    _normalize_date_to_yyyymmdd,
    _production_first_item,
    _production_material,
    _production_product_label,
    _production_quest_sales_state,
    _production_stage_label_from_stage,
    _spec_rows_whd,
    _whd_text,
)
from foms.services.datetime_kst import get_today_kst
from foms.services.erp_display import _erp_get_stage
from foms.services.orders.manager_names import manager_label_from_parties
from foms.services.notifications.drawing_deadline_alert import sheet_alert_line
from foms.services.production.drawing_arrival import sheet_wait_view
from foms.services.construction.as_visit_drawings import office_as_drawings
from foms.services.orders.schedule_row_kind import is_as_status
from foms.services.production.as_sheet import as_day_fields, as_sheet_day, as_sheet_fields, as_sheet_items
from foms.services.production.drawing_notes_read import attach_sheet_notes
from foms.services.production.ship_dates import due_day, order_ship_dates
from foms.services.production_drawing_gate_display import attach_production_drawing_gate
from foms.services.production_home_read_model import (
    PRODUCTION_HOME_STAGE_CODES,
    format_step_at_kst,
    production_home_stage,
    production_home_steps,
)
from foms.services.production.part_access import can_revert_completed, can_write_sheet, steps_lock
from foms.services.production.part_marks_query import order_marks
from foms.services.production.part_progress import complete_block_body, complete_ready, parts_in_use, parts_progress, step_api_extras
from foms.services.production.sheet_parts import sheet_part_extras
from foms.services.production.sheet_step_lines import sheet_step_lines
from foms.services.production.steps import PRODUCTION_WORK_STEP_DEFS

_PROD_SHEET_IMG_EXT = ('.png', '.jpg', '.jpeg', '.webp', '.gif', '.bmp')
_WEEKDAY_KO = '월화수목금토일'


def _prod_item_total_w_mm(item: dict[str, Any]) -> float:
    """항목의 총 가로 폭(mm). spec_rows 있으면 각 행 W 합, 없으면 spec_width/spec 평가.

    ``item_spec_w300_value``와 동일 규칙(÷300 이전의 원 폭값).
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
    """'W3100 × D500 × H2300'(전체 화면 시트 '만들 것', 시안 안 2). 칸이 여럿이면 ' / ' 로 잇는다. 값 없는 축은 뺀다.

    ``spec_rows`` 가 있으면 그것만 읽는다(규칙 정본 = production_dashboard_display ``_whd_text``).
    """
    if isinstance(item.get('spec_rows'), list) and item.get('spec_rows'):
        return _spec_rows_whd(item)
    return _whd_text(item)


def _prod_sheet_spec_rows_view(items: list[Any]) -> list[dict[str, Any]]:
    """규격 미니테이블 행: {label(품목), w(가로 mm 표시), whd(W×D×H 글), qty(수량)}."""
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
    """총 자수(모든 항목 W/300 합)을 소수 1자리 문자열로."""
    total = 0.0
    for item in items:
        total += item_spec_w300_value(item)
    return f"{total:.1f}"


def _prod_sheet_load_md(value: Any) -> str:
    """시공(상차) 예정일 → 'M/D'. 미정/파싱 실패 시 '-'."""
    norm = _normalize_date_to_yyyymmdd(value)
    if not norm:
        return '-'
    try:
        d = datetime.datetime.strptime(norm, '%Y-%m-%d').date()
    except (TypeError, ValueError):
        return '-'
    return f"{d.month}/{d.day}"


def _small_drawing_url(entry: dict[str, Any], view: str) -> str:
    """작은 줄(112x76 · 112x80) 그림 = 320px 작은 그림 길(key 에서 계산). 만들 수 없는 key 면 원본."""
    return list_thumb_url(str(entry.get('key') or '')) or view


def _prod_sheet_drawing_thumb(sd: dict[str, Any]) -> dict[str, str] | None:
    """도면 전달본 썸네일: resolve_final_drawing_files(고객컨펌 완료와 같은 함수)의 첫 이미지.

    전달 API 가 계산해 둔 현재 도면 목록(``drawing_current_files``, view_url/download_url
    same-origin)을 쓴다 — 고객컨펌 완료본과 같은 답이다. 이미지 파일을 우선 정렬해 <img> 렌더가
    가능한 항목을 앞세운다.
    """
    files = resolve_final_drawing_files(sd)
    ordered = sorted(
        files,
        key=lambda f: 0 if (f.get('filename') or '').lower().endswith(_PROD_SHEET_IMG_EXT) else 1,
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
    """도면 한 장의 품목 이름("거실장, 신발장") — 못 이으면 ''."""
    return ', '.join(n for n in (str(refs[u].get('product_name') or refs[u].get('name') or '').strip()
                                 for u in file_item_uids(sd, f) if u in refs) if n)


def _rework_pick(sd: dict[str, Any], user: Any) -> dict[str, Any]:
    """[수정 제작] 고르기 창 재료(설계서 2026-11-28 흐름 셋 §2-2 · 쿼리 0 — 이미 읽은 주문 JSON · 사용자 행).

    도면이 있는 주문 = 지금 도면 줄(``key`` · 번호 · 품목 · 작은 그림(그림 파일만 — 그 밖은 파일 이름) · 섞인 주문이면 공장 칩 ·
    ``locked`` = 반장이 못 고르는 남의 공장 도면의 글 "2공장에서 작업하는 도면이에요."), 도면이 없는 주문 = 공정 넷. 서버 문
    (``rework_sheets.read_pick``)과 같은 판정이다(지금 확정 도면 · ``can_write_sheet``).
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
            'thumb': _small_drawing_url(f, view) if view and name.lower().endswith(_PROD_SHEET_IMG_EXT) else '',
            'fac': factory_label(factory) if mixed else '',
            'locked': '' if can_write_sheet(user, factory) else other_factory_note(factory),
        })
    return {'kind': 'drawings', 'total': len(files), 'rows': rows}


def _prod_sheet_drawing_files(sd: dict[str, Any], user: Any = None) -> list[dict[str, Any]]:
    """도면 전달본 **전체**(저장 순서 = 도면 번호). 이미지는 kind 'image', 그 밖(PDF 등)은 'file'.

    한 공장 계정(``user``)이 섞인 주문을 보면 그 공장 장이 앞 — 순서만 바뀌고 ``no``(도면 번호)는 원래 그대로다.

    섞인 주문(2공장 장이 있는 주문, 설계서 2026-11-23 §8-3)은 2공장 장에 ``fac`` = "2공장"(목록 칩) — 1공장 장 · 한 공장 주문은 칸 없음.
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
            'no': f['_no'],  # 원래 도면 번호(화면 순서가 바뀌어도 이 번호를 그린다)
            'key': f['key'],  # 펜 기록을 장에 잇는 열쇠(2026-11-28 — 템플릿은 안 그린다)
            'kind': 'image' if name.lower().endswith(_PROD_SHEET_IMG_EXT) else 'file',
            'view': view,  # 큰 그림 · 눌러 크게 보기 = 원본
            'thumb': _small_drawing_url(f, view),  # 작은 줄만
            'download': (f.get('download_url') or view).strip(),
            'label': name,
            # 그림 위 제목 = 품목 이름(도면 칸 "도면 1 · 거실장"과 같은 이음 — 사장님 2026-11-26, 파일 이름 · 확장자 대신). 못 이으면 ''.
            'title': _drawing_title(sd, refs, f),
        }
        if mixed and sheet_factory(sd, f) == FACTORY_2:
            item['fac'] = factory_label(FACTORY_2)
        out.append(item)
    return out


#: 공정 체크 · 불량 기록 시각 → 'M/D HH:MM'(KST). 첫 화면 공정 칸과 같은 함수(production_home_read_model 로 옮김, 옛 이름 유지).
_format_at_kst = format_step_at_kst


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
    first_item, all_items = _production_first_item(sd, drawn_only=True)
    steps = production_home_steps(sd, mark_now=stage_label == '제작중')
    for step in steps:
        step['meta'] = ''
    raw_steps = ((sd.get('production') or {}).get('steps')) if isinstance(sd.get('production'), dict) else None
    if isinstance(raw_steps, list):
        by_key = {str(s.get('key')): s for s in raw_steps if isinstance(s, dict)}
        for step in steps:
            src = by_key.get(step['key'])
            if step['done'] and src:
                step['meta'] = ' · '.join(p for p in (str(src.get('by_name') or '').strip(), _format_at_kst(src.get('at'))) if p)
    production = sd.get('production') if isinstance(sd.get('production'), dict) else {}
    defects = production.get('defects') if isinstance(production.get('defects'), list) else []
    latest = defects[-1] if defects and isinstance(defects[-1], dict) else None
    return {
        'phone': phone or '-',
        'orderer_name': str(orderer.get('name') or '').strip(),
        'phone_digits': re.sub(r'\D', '', phone),
        'address': (site.get('address_full') or site.get('address_main') or '-'),
        'measurement_md': _prod_sheet_load_md(((sd.get('schedule') or {}).get('measurement') or {}).get('date')),
        'construction_label': _construction_label(construction_date),
        'construction_workers': _worker_names(sd),
        'product_label': _production_product_label(all_items or items),
        'material': _production_material(first_item),
        'drawing_files': _prod_sheet_drawing_files(sd, user),
        'steps': steps,
        'steps_done': sum(1 for s in steps if s['done']),
        # [제작 완료] 를 누를 수 있는지(검수까지 끝남) — 제작 완료 API 와 같은 한 함수(서버 · 화면 같은 규칙, 11-21).
        # 카드를 쓴 주문은 표시 줄로 판정한다(2026-11-23 §4-3) — 공정 칸 옆 "카드 3/5" · 손 체크 확인 창 장 수도 같은 값.
        'complete_ready': complete_ready(sd, marks),
        'final_sheet_count': len(resolve_final_drawing_files(sd)),
        'part_progress': parts_progress(sd, marks),
        # 도면이 있는 주문 = 공정 칸 켜기 거절 글(공정 API 와 같은 값 — 낡은 화면 · 옆 시트가 요청 없이 보인다, 사장님 2026-11-27)
        'per_sheet_note': step_api_extras(sd, marks).get('per_sheet'),
        # 도면이 있는 주문의 공정 칸 = 보기 줄 넷(사장님 2026-11-27 "도면이 주, 작업 시트는 보기" — 도면 0장 주문은 None, 체크 칸 그대로)
        'step_lines': sheet_step_lines(sd, marks, today),
        # 공정 칸 옆 "카드 3/5 · 2장 미완료" · [제작 완료] 까닭 · 바뀐 기록 번호(카드를 쓴 주문만 — 그 밖은 지금 글 그대로)
        **sheet_part_extras(sd, marks),
        'latest_defect': {
            'reason': str(latest.get('reason') or ''),
            'meta': ' '.join(p for p in (str(latest.get('by_name') or '').strip(), _format_at_kst(latest.get('at'))) if p),
        } if latest else None,
    }


def _drawing_wait(db: Any, order: Order, sd: dict[str, Any], today: datetime.date | None, lang: str = KO) -> dict[str, Any] | None:
    """안 내려온 주문(첫 화면 '도면·컨펌 기다림' 과 같은 판정)의 도면 칸 글 — 내려온 주문 · 첫 화면에 없는 단계는 None.

    설계서 2026-11-22-production-drawing-arrival-upgrade §5-7: 까닭 · 도면 담당 · 영업 담당 · 마감(기준 날 = 첫 화면과 같은 출고일).
    '알림 보냄 …' 줄(§9-6)은 도면 마감 알림 스위치가 켜졌을 때만 기록 줄 하나를 읽는다(안 내려온 주문만 +1, 꺼지면 쿼리 0).
    """
    raw_stage = _erp_get_stage(order, sd)
    if raw_stage not in PRODUCTION_HOME_STAGE_CODES or production_home_stage(raw_stage, False, [], False)[2] != 'wait':
        return None
    manager = manager_label_from_parties(sd.get('parties')) or '-'
    day = today or get_today_kst()
    # 마감 기준 = 첫 화면 띠 · 장과 같은 기준 출고일(사장님 2026-11-25 "출고 일정 = 제작 일정") — 이미 읽은 주문 칸, 쿼리 0
    view = sheet_wait_view(sd, due_day((d for d, _k in order_ship_dates(order)), day), manager, day, lang)
    view['alert_line'] = sheet_alert_line(db, order.id)
    return view


def _attach_as(db: Any, order: Order, sd: dict[str, Any], sheet: dict[str, Any], today: datetime.date, *, notes: bool) -> None:
    """AS 주문의 칸(내용 · AS 도면 · AS 줄이 서는 날)을 시트에 싣는다. AS 가 아니면 빈 값만."""
    # 사무실이 올린 AS 도면 — AS 주문만 쿼리 +1
    office_atts = office_as_drawings(db, [order.id]).get(order.id) if is_as_status(order) else None
    sheet.update(as_sheet_fields(order, sd, office_atts))
    as_day = as_sheet_day(order, today)  # AS 줄이 서는 날(첫 화면과 같은 날) — 없으면 시공일 글 그대로
    sheet['as_day_fields'] = as_day_fields(as_day)
    if as_day:
        sheet['construction_label'] = _construction_label(as_day.isoformat())
    if sheet['is_as']:
        # AS 도면은 맨 앞 · 보기만(펜 기록 없음). 장 수 · 공정 · 수정 제작은 처음 도면 기준 그대로(위에서 이미 계산)
        as_items = as_sheet_items(sd, office_atts)
        for item in as_items if notes else ():
            item['note'] = None
        sheet['drawing_files'] = as_items + sheet['drawing_files']


def _day_items_view(sd: dict[str, Any], items: list[Any], groups: list[Any], picked: Any) -> dict[str, Any]:
    """한 시공일만 볼 때의 품목 칸(머리 제품 이름 · 만들 것 · 총 자수 · 색상) — 그 날 품목으로만 다시 센다."""
    mine = items_on_day(sd, items, groups, picked)
    return {
        'total_units_display': _prod_sheet_total_units(mine),
        'spec_rows_view': _prod_sheet_spec_rows_view(mine),
        'cancelled_rows_view': _prod_sheet_spec_rows_view(items_on_day(sd, cancelled_after_confirm(sd), groups, picked)),
        'product_label': _production_product_label(mine),
        'material': _production_material(mine[0] if mine else None),
    }


def build_production_sheet_view(db: Any, order: Order, user: Any, *, full: bool = False,
                                today: datetime.date | None = None, notes: bool = False, lang: str = KO,
                                day: Any = None) -> dict[str, Any]:
    """작업 시트 뷰 모델. 쿼리: current run 1 + 도면 게이트 + 변경 알림(OrderEvent IN) — 옆 시트와 같다.
    ``full`` 이면 그 주문 표시 줄 +1(카드를 쓴 주문의 완료 판정 · 파트 진행, 설계서 2026-11-23 §4-3).

    Args:
        db: 세션. order: 이미 읽은 ``Order``. user: 보는 사람(변경 알림 ack 판정).
        full: 전체 화면 시트 키(전화·주소·도면 전체·공정·최근 불량 · 안 내려온 주문의 도면 칸 글 ``dw_wait``)를 덧붙인다.
        today: KST 오늘(시험 주입용, 없으면 ``get_today_kst()``) — 도면 마감 상태에만 쓴다.
        notes: ``full`` 일 때 도면 장마다 펜 기록 ``note``(작업 시트 화면만, 설계서 2026-11-28 §2-2 · 약속 3).
            스위치가 켜졌을 때만 기록 머리 읽기 +1 이고, '생산 기록 먼저 보기'를 켠 사람은 큰 그림 주소가 합친 그림이다.
        lang: 영어(``'en'`` — 태블릿 작업 시트, 설계서 2026-12-03)면 화면 글을 영어로(``lang_sheet.localize_sheet``, 쿼리 0). PC 는 한글.
        day: ``full`` 일 때 볼 시공일(주소 ``?day=``, ``all`` 이면 전부, 없으면 시공이 안 끝난 첫 차수) — 날짜 나눔 주문이면 그 날 도면만(:mod:`~foms.services.production.sheet_day`).
    """
    sd = _ensure_dict(order.structured_data)
    items = drop_no_drawing(active_items(sd))  # 취소 품목 · "도면 없음" 품목은 생산 시트에서 뺀다(DRAWING-PARTIAL-CONFIRM · 설계서 2026-12-16 (B))
    construction_date = (((sd.get('schedule') or {}).get('construction') or {}).get('date'))
    notes_raw = sd.get('notes')
    _prod = sd.get('production') if isinstance(sd.get('production'), dict) else {}
    _hold = _prod.get('hold') if isinstance(_prod.get('hold'), dict) else {}
    _rework = _prod.get('rework') if isinstance(_prod.get('rework'), dict) else {}
    has_run = (
        db.query(ProductionRun.id)
        .filter(ProductionRun.order_id == order.id, ProductionRun.is_current.is_(True))
        .first()
        is not None
    )
    stage_label = _production_stage_label_from_stage(order.erp_stage_code, has_run) or '기타'
    is_sales_approved = _production_quest_sales_state(sd, stage_label, order.erp_stage_code)[0]
    sheet: dict[str, Any] = {
        'id': order.id,
        'customer_name': (((sd.get('parties') or {}).get('customer') or {}).get('name')) or '-',
        'load_md': _prod_sheet_load_md(construction_date),
        'total_units_display': _prod_sheet_total_units(items),
        'spec_rows_view': _prod_sheet_spec_rows_view(items),
        'notes_text': notes_raw.strip() if isinstance(notes_raw, str) else '',
        'drawing_thumb': _prod_sheet_drawing_thumb(sd),
        'hold_active': stops_work(sd),
        'hold': work_hold(sd, order.status),  # 막지 않고 알려만 주는 보류. 스위치가 꺼져 있으면 None
        'hold_reason': (_hold.get('reason') or '').strip() if isinstance(_hold.get('reason'), str) else '',
        'rework_active': bool(_rework.get('active')),
        'rework_reason': (_rework.get('reason') or '').strip() if isinstance(_rework.get('reason'), str) else '',
        'rework_count': int(_rework.get('count') or 0),
        # 품목 하나만 취소된 주문(사장님 2026-12-02 답 204) — 머리 빨간 표 '화장대 취소' · '만들 것'에 치수 그대로 줄 그은 줄(총 자수는 뺀 값 그대로)
        'item_cancel_tag': cancel_tag(cancel_names(sd)),
        'cancelled_rows_view': _prod_sheet_spec_rows_view(cancelled_after_confirm(sd)),
        'hold_history': _prod.get('hold_history') if isinstance(_prod.get('hold_history'), list) else [],
        'stage': stage_label,
        'is_sales_approved': bool(is_sales_approved),
        # [제작 완료] 확인 창의 한 줄 — 서로 다른 시공일이 둘 이상일 때만 글이 있다.
        'production_split_note': production_split_note(sd),
    }
    attach_production_drawing_gate(db, [sheet], {order.id: order})
    _sc = collect_production_change_alerts(db, [order], user.id if user else None).get(order.id) or {"alerts": [], "history": []}
    sheet['change_alerts'] = _sc['alerts']
    sheet['has_changes'] = bool(_sc['alerts'])
    sheet['change_history'] = _sc['history']
    sheet['has_change_history'] = bool(_sc['history'])
    if full:
        marks = order_marks(db, order.id)
        sheet.update(_full_sheet_extras(sd, items, construction_date, stage_label, marks, today or get_today_kst(), user))
        mark_drawings(sheet['drawing_files'], sheet['hold'], sd)
        if notes:
            attach_sheet_notes(db, order, user, sheet['drawing_files'])
        _attach_as(db, order, sd, sheet, today or get_today_kst(), notes=notes)
        # 2공장(설계서 2026-11-23 §4-14): 섞인 주문만 공장 줄 · 공장 단추(한 공장 주문은 None — 지금 시트 그대로). 같은 표시 줄(쿼리 0)
        sheet['factory_sheet'] = factory_sheet_view(sd, marks, user, stage_label=stage_label)
        groups = order_date_groups(order, sd)
        sheet['day_pick'] = apply_sheet_day(sheet, groups, opening_day(order, groups, day))  # 그 날 도면만(사장님 2026-12-24) — 고른 날이 없으면 None
        sheet['head_day'] = sheet['day_pick'].day if sheet['day_pick'] else None
        attach_split(sheet, order, sd, marks, groups)
        if sheet['head_day']:
            sheet['construction_label'] = _construction_label(sheet['head_day'])
        if sheet['day_pick']:
            sheet.update(_day_items_view(sd, items, groups, sheet['day_pick']))
        sheet['date_sheet'] = date_sheet_view(sd, marks, user, stage_label=stage_label, groups=groups)  # 나눠 시공 날짜 단추(2026-12-17 §8-5) — 나눔 아니면 None
        # 파트 계정 · 파트도 반장도 아닌 생산팀 = 공정 단추 읽기 전용 + 한 줄(설계서 §15.4 · '승인 때 고친 것' 5 — 공정 API 403 과 같은 판정)
        # · 반장에게 장이 모두 남의 공장인 주문(비평 C02 — 공정 API 403 OTHER_FACTORY 와 같은 판정, 글 = 남의 공장 카드 글)
        lock = steps_lock(user)
        note = lock.message if lock else steps_factory_note(user, sd)
        # [완료 취소] · [수정 제작] 단추 = 반장 · 관리자만(사장님 2026-11-28 — 두 API 403 LEAD_REQUIRED 와 같은 함수). 파트 계정에게는 안 그린다.
        # 주문 전체 단추([보류] · [제작 시작] · [제작 시작 취소] · [제작 완료] · 공장 단추)도 같은 값으로 그린다(UI 평가 G10, 2026-11-29)
        sheet.update(steps_locked=bool(note), steps_locked_note=note or '', can_revert=can_revert_completed(user))
        # 검수 파트 계정은 공정 넷이 실제로 다 끝난 주문에서만 [제작 완료] · 자기 공장 [N공장 제작 완료](사장님 2026-11-29 답 63 "두 곳 다" —
        # 서버 문 can_complete_order 는 이미 받는다). 다른 주문 전체 단추(제작 시작 · 취소 · 보류)는 계속 반장 · 관리자만(답 46 · 54)
        sheet.update(can_finish=is_inspect_account(user), steps_all_done=steps_all_done(sd, marks))
        # 다시 만들 도면을 골라 수정 제작 중인 주문은 고른 도면 표시가 전부 미정이어도 도면으로 본다(parts_in_use) — 바뀐 기록 · [제작 완료] 까닭
        if not sheet['uses_cards'] and parts_in_use(sd, marks):
            sheet.update(uses_cards=True, complete_why=(complete_block_body(sd, marks) or {}).get('message', ''))
        # [수정 제작] 고르기 창 재료 — 그 단추가 그려지는 화면만(제작 완료 단계 · 반장 · 관리자), 그 밖은 None
        sheet['rework_pick'] = _rework_pick(sd, user) if sheet['can_revert'] and stage_label == '제작완료' else None
        # 막힌 도면이 있는 주문만 통째 작업 확인 창 본문 재료(2026-11-25 설계서 §2-4, 쿼리 0). 없으면 None
        sheet['fix_confirm'] = confirm_extras(sd).get('fix')
        sheet['dw_wait'] = _drawing_wait(db, order, sd, today, lang)  # 안 내려온 주문의 도면 칸 글(§5-7 · 알림 켬이면 +1)
    if lang == EN:
        localize_sheet(sheet, sd)
    return sheet
