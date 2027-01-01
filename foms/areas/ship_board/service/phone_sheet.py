"""휴대폰 세부 창에 보일 값을 만든다."""

from __future__ import annotations

import datetime
from types import SimpleNamespace
from typing import Any, Callable, Optional

from foms.areas.ship_assign.service.item_load import (
    visible_refs,
    item_load_lines,
    places_of_load,
)
from foms.areas.ship_assign.service.item_workers import (
    clean_names,
    day_item_names,
    order_names,
    split_outsource,
    stored_map,
    union_names,
)
from foms.areas.ship_assign.service.main_installers import main_applies, main_names
from foms.areas.ship_assign.service.order_days import (
    normalize_worker_name,
    visible_items_for_dates,
)
from foms.areas.ship_assign.service.separate_install import names_sd
from foms.areas.ship_board.service.balance_badge import balance_paid
from foms.areas.ship_board.service.item_lines import build_item_lines
from foms.areas.ship_board.service.phone_rows import day_label, row_time_text, time_tone
from foms.areas.ship_board.service.phone_split import (
    aside_views,
    drawing_keys,
    round_change,
    sheet_split,
)
from foms.areas.ship_board.service.rows import enrich_shipment_rows
from foms.areas.split_install.service.view import SplitView
from foms.services.auth.freelancer_lists import is_list_freelancer
from foms.services.construction.my_drawings import other_people_drawing_views
from foms.services.erp_display import _ensure_dict
from foms.services.erp_mobile_order_display import (
    MobileQueueBatchContext,
    batch_resolve_queue_attachment_preview_items,
    build_mobile_queue_order_row,
    drawing_attachment_counts,
)
from foms.services.erp_permissions import can_edit_shipment
from foms.services.erp_quest_display import load_assignee_user_map
from foms.services.erp_shipment_settings import (
    current_separate_map,
    load_erp_shipment_settings,
)
from foms.services.erp_template_filters import strip_product_w_filter
from foms.services.estimate_service import build_measurement_manager_phone_map
from foms.services.notifications.recipients import receiving_manager_names
from foms.services.orders.board_state_display import production_run_ids_for
from foms.services.orders.manager_names import normalize_name_list
from foms.services.orders.order_mutation_policy import normalize_team
from foms.services.orders.schedule_row_kind import ROW_DAY_ATTR, row_as_visit_too
from foms.services.partners.payments import unpaid_order_ids
from foms.services.partners.schedule_request import request_text, wish_day_request
from foms.services.production import inspect_photos
from foms.services.production.inspect_photo_field import field_view
from foms.services.shipment.packing_factory import packing_glance

_DRAWING = frozenset({'drawing'})
_DRAWING_WORKBENCH = 'erp_drawing_workbench.erp_drawing_workbench_detail'


def _names(shipment: dict[str, Any], key: str, single: str = '') -> list[str]:
    """출고 칸 이름 목록(도면 담당 · 시공자) — 도면 담당은 옛 한 칸 값도 읽는다."""
    raw = shipment.get(key)
    names = [str(v).strip() for v in (raw if isinstance(raw, list) else []) if str(v or '').strip()]
    if not names and single and shipment.get(single):
        names = [str(shipment.get(single)).strip()]
    return names


def sheet_site_extra(shipment: dict[str, Any]) -> list[str]:
    """현장 추가 정보 줄(글 또는 {text})."""
    out = []
    for value in shipment.get('site_extra') or []:
        text = str(value.get('text') or '').strip() if isinstance(value, dict) else str(value or '').strip()
        if text:
            out.append(text)
    return out


def _todo(card: dict[str, Any], order_id: int, detail_href: str,
          link: Callable[..., str]) -> Optional[dict[str, str]]:
    """할 일 단추(생산 단계로 넘기기 · 도면 창구 · 막힌 까닭).

    승인 · 다시 넘기기는 주문 화면의 같은 칸(``#foms-detail-quest``)으로 보낸다 — 권한 · 확인 창은 거기서.
    """
    quest = card.get('current_quest') or {}
    board = card.get('board_state') or {}
    board_drawing = bool(board) and board.get('link_endpoint') == _DRAWING_WORKBENCH
    actionable = bool(quest.get('title') and quest.get('approve_label') and not quest.get('all_approved')
                      and not quest.get('is_done') and (quest.get('can_assignee_approve') or quest.get('approvable_teams'))
                      and not board)
    drawing = not actionable and (card.get('stage_code') == 'DRAWING' or card.get('stage') in ('도면', 'DRAWING')
                                  or board_drawing)
    reason = quest.get('approve_blocked_reason') if quest.get('approve_blocked') else ''
    if actionable:
        return {'href': detail_href + '#foms-detail-quest', 'label': quest['approve_label'], 'reason': reason or ''}
    if drawing:
        label = board.get('link_label') if board_drawing else '도면 창구'
        return {'href': link(_DRAWING_WORKBENCH, order_id=order_id), 'label': label or '도면 창구',
                'reason': (board.get('title') if board_drawing else '') or reason or ''}
    if quest.get('is_done') and quest.get('can_retransition') and not board:
        return {'href': detail_href + '#foms-detail-quest', 'label': quest.get('retransition_label') or '',
                'reason': reason or ''}
    return {'href': '', 'label': '', 'reason': reason} if reason else None


def _card(db, order: Any, user: Any, settings: dict[str, Any]) -> tuple[dict[str, Any], set[int], int]:
    """카드 행 빌더를 이 주문 하나의 좁은 묶음 값으로 — (카드 자료, 생산 회차가 있는 주문 번호, 도면 수).

    쿼리: 도면 수 1 · 담당 이름 0~1 · 생산 회차 0~1(생산 단계만). 첨부 목록 · 미리보기 · 타임라인은 읽지 않는다.
    """
    sd = _ensure_dict(order.structured_data)
    run_ids = production_run_ids_for(db, [order], {order.id: sd})
    drawings = drawing_attachment_counts(db, [order]).get(order.id, 0)
    ctx = MobileQueueBatchContext(
        attachment_counts={order.id: drawings},
        user_map=load_assignee_user_map(db, sd),
        manager_phone_map=build_measurement_manager_phone_map(settings),
        drawing_preview_only=True,
        production_run_ids=run_ids,
    )
    return build_mobile_queue_order_row(db, order, user, batch_ctx=ctx), run_ids, drawings


def _people(card: dict[str, Any], sd: dict[str, Any], shipment: dict[str, Any], items: list,
            is_as: bool, day: str = '') -> dict[str, Any]:
    """담당 셋 · 현장추가 — 영업(카드와 같은 이름 · 전화 숫자) · 도면 담당 · 시공자(출고 칸) · 현장 추가 정보.

    화면 시공자 글은 그날 품목(``items``)의 시공자만(시공일이 나뉜 주문은 담당 줄도 그날 것만 보인다).
    품목마다 시공자를 안 나눈 주문은 주문 시공자 그대로다(``day_item_names`` 읽기 규칙). AS 를 받은 주문의 시공 줄은 화면 글만
    본 시공자 칸으로 읽는다(``names_sd``). 다만 그 줄 날(``day``)이
    본 시공자 칸을 적은 AS 접수 날 뒤면(다시 시공) 지금 시공자 칸이다. 고르기 단추(``workers``)는 고치는 칸인 지금 시공자 칸 그대로다.
    """
    manager = card.get('manager_name')
    workers = _names(shipment, 'construction_workers')
    sep_map = current_separate_map()
    shown_sd = names_sd(sd, is_as, day or None)
    shown = _names(shown_sd.get('shipment') or {}, 'construction_workers')
    day_names = (union_names(day_item_names(shown_sd, items, sep_map)) if items else []) or shown  # 그날 이름이 없으면 주문 시공자
    ours, outsource = split_outsource(day_names, sep_map)
    return {
        'manager': manager if manager not in (None, '', '-') else '',
        'manager_tel': ''.join(ch for ch in str(card.get('manager_phone') or '') if ch.isdigit()),
        'drawing_managers': _names(shipment, 'drawing_managers', 'drawing_manager'),
        'drawing_tels': _drawing_tels(),  # {이름: 전화 숫자} — 도면 · 시공 담당 이름을 누르면 전화
        'worker_tels': _worker_tels(),
        'workers': workers,  # 시공자 고르기 단추가 그대로 받는 전체 목록
        'workers_ours': ours,  # 화면 글 — 우리 시공자만, 외주 시공 이름은 끝에 따로
        'workers_out': outsource,
        'site_extra': sheet_site_extra(shipment),
    }


def _drawing_tels() -> dict[str, str]:
    """출고 설정 도면담당자 전화 — {이름: 숫자만}. 설정은 요청당 한 번만 읽는다(요청 캐시)."""
    phones = load_erp_shipment_settings().get('drawing_manager_phone') or {}
    return {n: d for n, d in ((n, ''.join(ch for ch in str(v) if ch.isdigit())) for n, v in phones.items()) if d}


def _worker_tels() -> dict[str, str]:
    """출고 설정 시공자 전화 — {이름: 숫자만}(요청 캐시)."""
    rows = load_erp_shipment_settings().get('construction_workers') or []
    pairs = ((r.get('name'), ''.join(ch for ch in str(r.get('phone') or '') if ch.isdigit())) for r in rows if isinstance(r, dict))
    return {n: d for n, d in pairs if n and d}


def _packing(sd: dict[str, Any]) -> dict[str, Any]:
    """[패킹 열기] 단추 속성 — 공장 꼴(2공장 장이 섞인 주문)이면 공장 패킹 창(``data-foms-pf-trigger``)."""
    return {'split': bool(packing_glance(sd))}


def _product_names(items: list) -> str:
    """그날 품목 이름 ' + ' 로(같은 이름은 한 번, 뒤 W 숫자 뺌) — 세부 창 '제품' 줄."""
    names: list[str] = []
    for it in items or []:
        name = strip_product_w_filter((it.get('product_name') or '') if isinstance(it, dict) else '') or ''
        if name and name not in names:
            names.append(name)
    return ' + '.join(names)


def _load_view(db, order: Any, sd: dict[str, Any], *, is_as: bool, editable: bool, target_date: str) -> dict[str, Any]:
    """세부 창 상차 칸 자료 — 그날 시공하는 제품 줄(``item_load_lines`` 중 그날 품목) · 들르는 곳 · 바뀌면 알림을 받을 시공자 이름.

    시공일이 나뉜 주문(11일 · 14일 이틀)은 연 날짜에 시공하는 제품만 싣는다 — PC 세부 창 ``day_load_lines`` 와 같은
    그날 품목(``visible_items_for_dates``)을 지금 ``structured_data`` 사본에서 다시 골라 객체 동일성으로 맞춘다. 외주 품목 줄은 '외주'로 남는다.
    AS 줄 · 제품 없음은 빈 칸. 알림 이름은 주문 시공자 + 제품별 시공자 전부 중 실제로 받는 사람이 있는 이름(쿼리 0~2 — 고칠 수 없는 사람은 알림 이름을 안 읽는다).
    """
    lines = [] if is_as else item_load_lines(order)
    if lines:
        order.shipment_visible_items = visible_items_for_dates(order, target_date=target_date or None)
        visible = visible_refs(order)
        lines = lines if visible is None else [ln for ln in lines if ln['ref'] in visible]
    if not lines:
        return {'lines': [], 'places': [], 'notify': []}
    who = names_sd(sd, is_as, target_date or None)  # 시공 줄은 본 시공자 칸(AS 를 받은 주문 — 그날 가는 사람에게 알린다)
    split = [clean_names(v) for v in (stored_map(who) or {}).values()]
    names = normalize_name_list(union_names([order_names(who), *split]))
    places = sorted({p for ln in lines if not ln['outsource'] for p in places_of_load(ln['load'])})
    return {'lines': lines, 'places': places,
            'notify': receiving_manager_names(db, names, order.id) if names and editable else []}


def is_installer(user: Any) -> bool:
    """시공팀 사람인가(관리자 뺌) — 세부 창에서 할 일 단추(도면 창구 등) · [QR 라벨] · 아래 [주문 열기] 줄을 뺀다."""
    return bool(user) and getattr(user, 'role', None) != 'ADMIN' and normalize_team(getattr(user, 'team', None)) == 'CONSTRUCTION'


def _order_view(order: Any, user: Any, card: dict[str, Any], sd: dict[str, Any], *, unpaid: bool, target_date: str,
                today: datetime.date) -> dict[str, Any]:
    """창 머리에 보일 그날 글 · 주문한 사람 · 잔금 · 협력사 요청."""
    return {
        'day': day_label(target_date, today) if target_date else None, 'date': target_date or '',
        'orderer': card.get('orderer_name') or '',
        'urgent': bool((card.get('alerts') or {}).get('urgent')),
        'unpaid': unpaid,
        'paid': balance_paid(order, user),
        'partner_request': request_text(wish_day_request(sd, order.erp_stage_code or '')),
    }


def _separate_view(sheet_sep: Any, is_as: bool) -> dict[str, Any]:
    """별도 시공 배지. '외주 시공' 배지는 담당 칸과 상차 칸이 이미 알려 주므로 뺀다."""
    return {
        'badges': [b for b in getattr(sheet_sep, 'badges', ()) or () if b[0] != 'outsource'],
        'load_mark': getattr(sheet_sep, 'load_mark', None),
        'separate': bool(getattr(sheet_sep, 'separate', False)) and not is_as,
    }


def _order_links(order: Any, link: Callable[..., str], can_edit_order: bool) -> dict[str, str]:
    """주문 상세와 주문 수정 주소. 고칠 수 없는 사람에게는 수정 주소가 빈 글자다."""
    back = 'erp_shipment_dashboard'
    return {
        'detail_href': link('erp_dashboard.erp_order_mobile_detail', order_id=order.id, return_to=back),
        'edit_href': (link('order_edit.edit_order', order_id=order.id, open='erp-order', return_to=back)
                      if can_edit_order else ''),
    }


def phone_sheet_context(db, order: Any, user: Any, *, target_date: str, settings: dict[str, Any], sheet_sep: Any,
                        is_as: bool, can_edit_order: bool, today: datetime.date, items: list,
                        link: Callable[..., str]) -> dict[str, Any]:
    """폰 세부 창 ``phone`` 자료. 이미 읽은 주문 · 설정 · 별도 판정을 받는다.

    Args:
        db: 세션.
        order: 주문(``structured_data`` 사전, 그날 줄 종류가 붙은 것).
        user: 보는 사람.
        target_date: 그 줄 날짜('YYYY-MM-DD' 또는 '').
        settings: 출고 설정(요청당 한 번 읽은 것).
        sheet_sep: 그날 별도 시공 판정.
        is_as: 그날 AS 방문 줄인가.
        can_edit_order: 주문 수정 링크를 보일 사람인가(목록과 같은 판정).
        today: KST 오늘.
        items: 그날 품목.
        link: endpoint 이름과 값을 받아 주소를 만드는 함수.

    Returns:
        템플릿 ``phone`` 사전. ``run_ids`` 는 준비 칸이 다시 묻지 않게 넘긴다.
    """
    sd = _ensure_dict(order.structured_data)
    shipment = sd.get('shipment') if isinstance(sd.get('shipment'), dict) else {}
    card, run_ids, drawings = _card(db, order, user, settings)
    enrich_shipment_rows([order])
    links = _order_links(order, link, can_edit_order)
    time = row_time_text(order)
    unpaid = bool(getattr(order, 'partner_org_id', None)) and order.id in unpaid_order_ids(db, [order.id])
    installer = is_installer(user)
    split = sheet_split(order, target_date or '', is_office=not installer)
    product = _product_names(items) or (strip_product_w_filter(order.product or '') or '')
    photos = inspect_photos.rows_by_order(db, [order.id]).get(order.id, [])
    return {
        'installer': installer,
        'split': split, 'change': round_change(getattr(order, 'shipment_change_alerts', None) or [], split),
        'insp': field_view(order, photos, user=user, day=target_date or '', product=product, split=split),  # 공장 검수 사진(쿼리 1번)
        **_order_view(order, user, card, sd, unpaid=unpaid, target_date=target_date, today=today),
        'product': product,
        'time': time, 'tone': time_tone(time), 'as_visit_too': row_as_visit_too(order),
        **_people(card, sd, shipment, items, is_as, target_date),
        **_separate_view(sheet_sep, is_as),
        'load': _load_view(db, order, sd, is_as=is_as, editable=can_edit_shipment(user), target_date=target_date),
        **_drawing_counts(order, user, target_date, split, drawings),
        'packing': _packing(sd),
        'rec_link': getattr(order, 'shipment_as_recommendation_link', None),
        'todo': None if installer else _todo(card, order.id, links['detail_href'], link),
        **links,
        'run_ids': run_ids,
    }


def _hidden_views(order: Any, user: Any, day: str) -> set[str]:
    """시공팀이면 그날 다른 사람 품목 도면(시공 탭 현장 도면과 같은 규칙). 그 밖은 빈 묶음."""
    return other_people_drawing_views(order, user, day) if day and is_installer(user) else set()


def _drawing_counts(order: Any, user: Any, day: str, split: Optional[SplitView], drawings: int) -> dict[str, int]:
    """[도면 n장]에 적을 수와 그 아래 접어 둘 수. 시공팀은 그날 남의 도면을 빼고, 분할시공은 다른 차수 도면을 접는다."""
    aside = aside_views(order, split)
    hidden = _hidden_views(order, user, day) - aside
    return {'drawing_count': max(0, drawings - len(hidden) - len(aside)), 'drawings_aside': len(aside) if drawings else 0}


def phone_drawings(db, order: Any, *, user: Any = None, day: str = '',
                   split: Optional[SplitView] = None) -> list[dict[str, str]]:
    """[도면 n장]을 눌렀을 때 받는 도면 미리보기(카드와 같은 고르기 — 교체된 옛 도면 뺌). 쿼리 1.

    시공팀은 그날(``day``) 내 품목 도면만 — 누구 것인지 모르는 장은 그대로 둔다(``other_people_drawing_views``).
    분할시공(``split``)이면 다른 차수 도면도 남기고, 화면이 나눠 그리도록 도면마다 ``key`` 를 단다."""
    sd = _ensure_dict(order.structured_data)
    items = batch_resolve_queue_attachment_preview_items(
        db, [order.id], categories=_DRAWING, structured_data_by_order={order.id: sd}
    ).get(order.id, [])
    hidden = _hidden_views(order, user, day) - aside_views(order, split)
    shown = [it for it in items if it.get('view') not in hidden]
    if split is None:
        return shown
    keys = drawing_keys(order)
    return [{**it, 'key': keys.get(it['view'], '')} for it in shown]


__all__ = ['phone_drawings', 'phone_sheet_context']


def phone_assign_view(order: Any, items: list, sheet_sep: Any, sep_map: dict[str, str], user: Any, *, is_as: bool) -> Optional[dict[str, Any]]:
    """세부 창 [시공자 고르기] 자료 — 지정 권한이 없으면 None(PC 이름판과 같은 기준). 쿼리 0.

    Returns:
        ``{'lines', 'json', 'multi', 'single_ref', 'main', 'main_workers'}`` — ``lines`` = 품목 줄(참조 · 제품 이름 · 자수 · 이름)
        또는 빈 목록(AS 줄 · 판정 없음), ``json`` = 이름판 체크 목록 자료, ``multi`` = 품목마다 단추를 둘 주문.
        ``main`` = 본 시공자를 보이는 끝난 시공 줄 — 고르면 본 시공자 칸만 고친다(``main_row``, AS 담당은 그대로),
        ``main_workers`` = 그 줄 단추가 받을 본 시공자 이름.
    """
    if not can_edit_shipment(user) or is_list_freelancer(user):
        return None
    main = bool(not is_as and main_applies(order.structured_data, getattr(order, ROW_DAY_ATTR, None)))
    il = None
    if not is_as:
        proxy = SimpleNamespace(structured_data=order.structured_data, shipment_visible_items=items)
        il = build_item_lines(proxy, sheet_sep, lambda n: None, lambda n: sep_map.get(normalize_worker_name(n), ''))
    multi = bool(il and len(il['lines']) > 1)
    return {'lines': il['lines'] if il else [], 'json': il['json'] if il else [], 'multi': multi,
            'single_ref': (il['lines'][0]['ref'] if il and il['per_item'] and len(il['lines']) == 1 else ''),
            'main': main, 'main_workers': main_names(order.structured_data) if main else []}
