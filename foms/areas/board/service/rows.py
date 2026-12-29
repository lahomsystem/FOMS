"""현황판 목록의 한 줄을 만들고 거르고 줄 세운다."""

from __future__ import annotations

import datetime
from typing import Any, NamedTuple

from foms.core.company import current_company
from foms.services.auth.partner_scope import partner_mark_name
from foms.services.erp_display import (
    _ensure_dict,
    _erp_alerts,
    _erp_get_stage,
    _erp_has_media,
)
from foms.services.erp_mobile_order_display import (
    product_subtitle_from_sd,
    resolve_manager_phone_for_queue,
    stage_badge_label,
    stage_badge_modifier,
)
from foms.services.erp_policy import (
    DEFAULT_OWNER_TEAM_BY_STAGE,
    STAGE_NAME_TO_CODE,
    recommend_owner_team,
)
from foms.services.erp_quest_display import (
    build_current_quest_payload,
    resolve_order_role_assignees,
)
from foms.services.estimate_service import build_measurement_manager_phone_map
from foms.services.integrations.naver_commerce.constants import SOURCE_MARKER
from foms.services.order_hold.listing import CHECK_ALERT, can_change_in_list, hold_row, settle_alerts
from foms.services.order_hold.listing_queries import in_check_order
from foms.services.orders.board_state_display import build_board_state
from foms.services.orders.manager_names import manager_label_from_parties
from foms.services.orders.state_axes import erp_row_is_on_hold
from foms.services.partners.schedule_request import pending_request, request_text


#: 직원이 챙길 알림. `alert_type` 으로 고를 수 있는 것도 이 다섯뿐이라, 다른 글자가 오면 거르지 않는다.
_ALERT_TYPES = ('urgent', 'measurement_d4', 'construction_d3', 'production_d2', 'drawing_overdue')

#: 표 머리글을 눌러 줄 세울 때 보는 주문 칸.
_DATE_SORT_COLUMNS = {
    'measure_date': 'erp_measurement_date',
    'construction_date': 'erp_construction_date',
}

#: 날짜가 없는 주문을 맨 뒤로 보내는 값.
_NO_DATE = '9999-99-99'


class _Shared(NamedTuple):
    """한 화면의 모든 줄이 함께 쓰는 값."""

    current_user: Any
    user_map: dict[int, str]
    unassigned_ids: set[int]
    run_ids: set[int]
    manager_phones: dict[str, str]
    can_change_hold: bool


class _Progress(NamedTuple):
    """주문 하나가 어느 단계에 있고 무엇이 급한지."""

    stage: str
    stage_code: str
    alerts: dict[str, Any]
    has_media: bool
    attachments_count: int
    quest: dict[str, Any] | None


def build_orders_row_dtos(page_orders, page_sds, att_counts, user_map, current_user,
                          unassigned_intake_ids=None, production_run_ids=None):
    """주문마다 템플릿이 그릴 값을 모아 줄 목록으로 돌려준다.

    Args:
        page_orders: 보여 줄 주문. 이미 거르고 줄 세운 것이다.
        page_sds: 주문 번호 -> 주문 문서.
        att_counts: 주문 번호 -> 첨부 수.
        user_map: 직원 번호 -> 이름.
        current_user: 지금 화면을 보는 직원.
        unassigned_intake_ids: 아직 '담당 미지정' 계정이 맡고 있는 주문 번호. 없으면 배지를 달지 않는다.
        production_run_ids: 지금 제작하고 있는 주문 번호.
    """
    shared = _Shared(
        current_user=current_user,
        user_map=user_map,
        unassigned_ids=unassigned_intake_ids or set(),
        run_ids=production_run_ids or set(),
        # 줄마다 출고 설정을 다시 읽지 않도록 한 번만 읽어 나눠 쓴다.
        manager_phones=build_measurement_manager_phone_map(),
        can_change_hold=can_change_in_list(current_user),
    )
    return [_row(o, page_sds[o.id], att_counts.get(o.id, 0), shared) for o in page_orders]


def _row(o, sd, attachments_count: int, shared: _Shared) -> dict[str, Any]:
    progress = _progress_of(o, sd, attachments_count, shared)
    return {
        **_order_fields(o),
        **_document_fields(sd),
        **_people_fields(o, sd, progress.stage_code, shared),
        **_progress_fields(o, sd, progress, shared),
        'product_subtitle': product_subtitle_from_sd(sd),
        'role_assignees': resolve_order_role_assignees(sd, order=o, user_map=shared.user_map),
    }


def _progress_of(o, sd, attachments_count: int, shared: _Shared) -> _Progress:
    stage = _erp_get_stage(o, sd)
    stage_code = _stage_code(stage)
    return _Progress(
        stage=stage,
        stage_code=stage_code,
        alerts=settle_alerts(_erp_alerts(o, sd, attachments_count), sd, o.status),
        has_media=_erp_has_media(o, attachments_count),
        attachments_count=attachments_count,
        quest=build_current_quest_payload(
            sd=sd,
            stage=stage,
            stage_code=stage_code,
            order=o,
            current_user=shared.current_user,
            user_map=shared.user_map,
        ),
    )


def _order_fields(o) -> dict[str, Any]:
    return {
        'id': o.id,
        'status': o.status or '',
        'received_date': o.received_date or '',
        'is_erp_order': o.is_erp_order,
        'is_self_measurement': o.is_self_measurement,
        'is_regional': o.is_regional,
    }


def _document_fields(sd) -> dict[str, Any]:
    customer = (sd.get('parties') or {}).get('customer') or {}
    site = sd.get('site') or {}
    schedule = sd.get('schedule') or {}
    return {
        'structured_data': sd,
        'customer_name': customer.get('name') or '-',
        'phone': customer.get('phone') or '-',
        'address': site.get('address_full') or site.get('address_main') or '-',
        'measurement_date': (schedule.get('measurement') or {}).get('date'),
        'construction_date': (schedule.get('construction') or {}).get('date'),
    }


def _people_fields(o, sd, stage_code: str, shared: _Shared) -> dict[str, Any]:
    parties = sd.get('parties') or {}
    manager_name = manager_label_from_parties(parties)
    return {
        'manager_name': manager_name or '-',
        # 담당자를 적어 넣었는데도 '담당 미지정' 배지가 뜨면 적은 이름이 가려진다. 그래서 '담당' 칸과 같은 값을 본다.
        'is_unassigned_intake': o.id in shared.unassigned_ids and not manager_name,
        # naver_linked 로 정하지 않는다. 직원이 넣은 주문에 네이버 결제만 붙여도 켜지는 값이라 출처가 아니다.
        'channel_source': 'NAVER' if sd.get('source') == SOURCE_MARKER else None,
        'partner_name': partner_mark_name(o, sd),
        # 협력사가 바라는 시공일. 우리 시공일이 정해지면 빈 글이 된다.
        'partner_requested_construction': request_text(pending_request(sd, stage_code)) if o.partner_org_id else '',
        'manager_phone': resolve_manager_phone_for_queue(parties, order=o, manager_phone_map=shared.manager_phones),
        'orderer_name': (parties.get('orderer') or {}).get('name') or None,
    }


def _progress_fields(o, sd, progress: _Progress, shared: _Shared) -> dict[str, Any]:
    stage, stage_code = progress.stage, progress.stage_code
    return {
        'owner_team': _owner_team(sd, stage_code),
        'stage': stage,
        'stage_code': stage_code,
        'alerts': progress.alerts,
        'has_media': progress.has_media,
        'attachments_count': progress.attachments_count,
        'recommended_owner_team': recommend_owner_team(sd) or None,
        'current_quest': progress.quest,
        'board_state': build_board_state(
            o, sd, stage_code, has_current_run=o.id in shared.run_ids, current_quest=progress.quest
        ),
        'stage_badge_modifier': stage_badge_modifier(stage),
        'stage_badge_label': stage_badge_label(stage),
        'is_on_hold': erp_row_is_on_hold(o, stage_code),
        # 보류 스위치가 꺼져 있으면 None 이다. 그때는 위의 값으로 '보류' 표만 단다.
        'hold': hold_row(o, sd, shared.can_change_hold),
    }


def _stage_code(stage: str) -> str:
    return STAGE_NAME_TO_CODE.get(stage, stage)


def _owner_team(sd, stage_code: str) -> str | None:
    if stage_code in ('MEASURE', 'CONFIRM') and _is_our_brand(sd):
        return 'CS'
    return DEFAULT_OWNER_TEAM_BY_STAGE.get(stage_code)


def _is_our_brand(sd) -> bool:
    """발주사가 우리 브랜드인가. 이런 주문의 실측과 컨펌은 영업팀이 아니라 CS팀이 맡는다."""
    orderer = ((sd or {}).get('parties') or {}).get('orderer') or {}
    return current_company().brand_keyword in (orderer.get('name') or '').strip()


def _filter_dashboard_orders(orders, f_has_alert, f_alert_type, f_team, is_admin, focus_order_id) -> list:
    """주문을 알림과 팀으로 거르고, 줄 세울 때 쓸 값과 함께 돌려준다."""
    filtered = []
    for o in orders:
        sd = _ensure_dict(o.structured_data)
        stage = _erp_get_stage(o, sd)
        alerts = settle_alerts(_erp_alerts(o, sd, 0), sd, o.status)
        # 검색 결과에서 눌러 들어온 주문은 조건에 맞지 않아도 보여 준다.
        is_focused = bool(focus_order_id and o.id == focus_order_id)
        if is_focused or (
            _has_wanted_alert(alerts, f_has_alert, f_alert_type)
            and (not f_team or is_admin or _is_for_team(sd, stage, f_team))
        ):
            filtered.append({'_order': o, '_sd': sd, 'stage': stage, 'alerts': alerts})
    return filtered


def _has_wanted_alert(alerts: dict[str, Any], f_has_alert, f_alert_type) -> bool:
    if f_has_alert == '1' and not any(alerts.get(kind) for kind in (*_ALERT_TYPES, CHECK_ALERT)):
        return False
    return f_alert_type not in _ALERT_TYPES or alerts[f_alert_type]


def _is_for_team(sd, stage: str, team: str) -> bool:
    """실측과 컨펌 단계의 주문을 이 팀이 맡는가. 다른 단계는 DB 에서 이미 걸렀으므로 모두 통과한다."""
    if _stage_code(stage) not in ('MEASURE', 'CONFIRM'):
        return True
    return team in ('CS' if _is_our_brand(sd) else 'SALES', 'MEASURE')


def _sort_dashboard_rows(filtered, f_sort, f_sort_dir, f_risk, f_hold='') -> list:
    """한 쪽 안의 주문을 화면에 보일 차례로 세운다. 날짜와 위험 순서는 DB 에서 쪽을 나눈 차례와 같아야 한다."""
    if f_sort in _DATE_SORT_COLUMNS:
        return _by_date_column(filtered, _DATE_SORT_COLUMNS[f_sort], is_descending=f_sort_dir == 'desc')
    if f_hold:
        return in_check_order(filtered)
    if f_risk:
        return sorted(filtered, key=lambda item: _risk_order(item['_order'], f_risk))
    if f_sort == 'schedule':
        return sorted(filtered, key=lambda item: _nearest_schedule(item['_sd'] or {}))
    if f_sort == 'amount':
        return sorted(filtered, key=lambda item: _items_total(item['_sd'] or {}), reverse=True)
    return _newest_first(filtered)


def _newest_first(items: list) -> list:
    return sorted(items, key=lambda item: item['_order'].id, reverse=True)


def _by_date_column(items: list, column: str, *, is_descending: bool) -> list:
    """날짜 차례로 세운다. 날짜가 같으면 최신 주문이 먼저고, 날짜가 없는 주문은 어느 방향이든 맨 뒤다."""
    def day(item: dict) -> str:
        return getattr(item['_order'], column) or ''

    newest = _newest_first(items)
    dated = [item for item in newest if day(item)]
    undated = [item for item in newest if not day(item)]
    return sorted(dated, key=day, reverse=is_descending) + undated


def _risk_order(o, risk: str) -> tuple[str, int]:
    """먼저 챙길 주문이 앞에 오게 하는 값. 도면은 오래 멈춘 것부터, 나머지는 날짜가 이른 것부터다."""
    if risk == 'drawing_stalled':
        return (o.erp_stage_updated_at or datetime.datetime.max).isoformat(), -o.id
    day = o.erp_measurement_date if risk == 'measure_unassigned' else o.erp_construction_date
    return day or _NO_DATE, -o.id


def _nearest_schedule(sd: dict) -> str:
    schedule = sd.get('schedule') or {}
    return min(str((schedule.get(kind) or {}).get('date') or _NO_DATE) for kind in ('measurement', 'construction'))


def _items_total(sd: dict) -> int:
    return sum(_price(item) for item in sd.get('items') or [] if isinstance(item, dict))


def _price(item: dict) -> int:
    """제품 값. 숫자로 읽을 수 없는 글은 0원으로 친다."""
    raw = item.get('price') or item.get('amount') or 0
    try:
        return int(str(raw).replace(',', '').strip() or 0)
    except ValueError:
        return 0
