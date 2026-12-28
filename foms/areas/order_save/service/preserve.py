"""저장할 때 화면이 보내지 않은 값과 서버가 맡은 값을 지킨다."""

import copy
from typing import Any, Optional, Tuple

from foms.areas.order_rules.service.order_flags import is_erp_order_record
from foms.areas.order_rules.service.readers import (
    first_product_name_from_structured_data as _first_product_name_from_structured_data,
    normalize_construction_workers as _normalize_construction_workers,
)
from foms.areas.order_rules.service.stage_moves import normalize_main_stage, override_pins_stage
from foms.areas.order_save.queries.preserve import pin_form_stage_to_server
from foms.areas.order_save.schemas.save import CUSTOMER_PLACEHOLDERS, PRODUCT_PLACEHOLDERS
from foms.core.company import current_company
from foms.services.datetime_kst import now_utc_naive
from foms.services.orders.as_assignees import note_assign_on_change
from foms.services.orders.estimate_defaults import ERP_DRAFT_PLACEHOLDER_PHONE
from foms.services.shipment.item_workers import ITEM_WORKERS_KEY, is_split
from foms.services.shipment.main_installers import (
    MAIN_INSTALLERS_KEY,
    MAIN_ITEM_WORKERS_KEY,
    MAIN_UNTIL_KEY,
    keep_main_on_change,
)
from models import Order


def missing_required_structured_fields(structured_data: dict) -> list[str]:
    parties = structured_data.get('parties') or {}
    customer = (parties.get('customer') or {}) if isinstance(parties, dict) else {}
    site = structured_data.get('site') or {}

    customer_name = (customer.get('name') or '').strip()
    customer_phone = (customer.get('phone') or '').strip()
    address = (
        (site.get('address_full') or site.get('address_main') or '').strip()
        if isinstance(site, dict) else ''
    )
    product_name = _first_product_name_from_structured_data(structured_data)

    missing = []
    if not customer_name or customer_name in CUSTOMER_PLACEHOLDERS:
        missing.append('고객명')
    if not customer_phone or customer_phone == ERP_DRAFT_PLACEHOLDER_PHONE:
        missing.append('전화번호')
    if not address or address == '-':
        missing.append('주소')
    if not product_name or product_name in PRODUCT_PLACEHOLDERS:
        missing.append('제품명')
    return missing


def preserve_or_normalize_construction_workers(old_sd: dict, structured_data: dict,
                                                actor: Optional[Tuple[Optional[int], str]] = None) -> None:
    """Keep shipment construction workers unless the caller explicitly sends the field.

    품목마다 시공자를 나눈 주문(``shipment.item_workers`` 가 있음)이면 폼이 보낸 시공자 칸을 버리고 저장된 값(합친 목록 ·
    품목 칸)을 지킨다 — 폼은 연 순간의 합친 목록을 늘 다시 보내서, 받으면 저장 한 번에 품목 칸이 무너진다.
    """
    shipment = structured_data.get('shipment')
    old_shipment = old_sd.get('shipment') if isinstance(old_sd.get('shipment'), dict) else {}
    if is_split(old_sd):
        if not isinstance(shipment, dict):
            shipment = {}
            structured_data['shipment'] = shipment
        shipment['construction_workers'] = copy.deepcopy(old_shipment.get('construction_workers') or [])
        shipment[ITEM_WORKERS_KEY] = copy.deepcopy(old_shipment[ITEM_WORKERS_KEY])
        return
    old_workers = _normalize_construction_workers(
        old_shipment.get('construction_workers') if isinstance(old_shipment, dict) else None
    )
    if shipment is None:
        if old_workers:
            structured_data['shipment'] = {'construction_workers': old_workers}
        return
    if not isinstance(shipment, dict):
        structured_data['shipment'] = {'construction_workers': old_workers} if old_workers else {}
        return
    if 'construction_workers' not in shipment:
        if old_workers:
            shipment['construction_workers'] = old_workers
        return
    shipment['construction_workers'] = _normalize_construction_workers(
        shipment.get('construction_workers')
    )
    # AS 를 받은 주문에서 시공 담당자를 바꾸면 바꾸기 전 이름을 본 시공자 칸에 남긴다(아직 비었을 때만 — main_installers).
    keep_main_on_change(old_sd, structured_data)
    if actor is not None:  # 접수 뒤 열린 AS 차수가 있으면 새 기사 이름을 그 차수 이력에 이어 붙인다(주문 화면 길).
        note_assign_on_change(old_sd, structured_data, at=now_utc_naive().isoformat(),
                              by_id=actor[0], by=actor[1], via='order')


_OPERATIONAL_TOP_LEVEL_KEYS = (
    # Drawing lifecycle is managed by dedicated drawing APIs, not by the ERP order form.
    'drawing',
    'blueprint',
    'drawing_status',
    'drawing_transferred',
    'drawing_confirmed_at',
    'drawing_confirmed_by',
    'drawing_current_files',
    'drawing_excluded_files',
    'drawing_transfer_history',
    'last_drawing_transfer',
    'drawing_assignees',
    # 도면 마법사 캔버스 상태(서버 소유 — 폼은 렌더하지도 보내지도 않는다).
    # 폼이 보내지 않으므로 여기 없으면 폼 저장 한 번에 마법사의 장 · 판이 통째로 사라진다.
    # form_projection 의 일반 보존 규칙도 지키지만, 서버 소유 키라는 것을 이 목록에 남긴다.
    'drawing_wizard',
    # 시공 체크리스트(서버 소유 — 마법사 저장과 기사님 확인만 쓴다).
    'install_checklist',
    # 완료 주문 AS 도면 차수(서버 소유 — /api/orders/<id>/drawing/as/* 와 AS 접수만 쓴다).
    # 빠지면 폼 저장 한 번에 차수가 사라진다.
    'as_drawing',
    'as_drawing_status',
    # 재시공(장 하나만 다시 만들기) 건(서버 소유 — /api/orders/<id>/remake* 만 쓴다).
    'remake',
    # Estimate preview manual rows are edited from the contract tab, not the main form.
    'estimate_preview',
    # ChannelTalk manual push history (server-managed on /api/channel/push-manual,
    # /api/channel/push-estimate). Never rendered by the form, so preserve across PUTs.
    # 마지막 줄은 도면방 PUSH 이력(서버 소유 — 폼은 렌더하지도 보내지도 않는다).
    'channeltalk_push',
    'channeltalk_push_drawing',
    'channeltalk_push_estimate',
    'channeltalk_push_as',
    'channeltalk_push_measure_room',
    'channeltalk_push_drawing_room',
    # 완료 주문 AS 도면 도면방 PUSH 이력 — 원래 도면 이력과 따로.
    'channeltalk_push_as_drawing_room',
    'channeltalk_push_urgent_measure',
    # 실측 예약 안내 알림톡을 보낸 기록. 서버만 쓰고 폼은 보내지 않는다. 여기 없으면 **저장 한 번에 사라지고**,
    # 저장 바로 뒤에 도는 maybe_send_measure_alimtalk 이 보낸 기록을 못 찾아 같은 안내가 고객에게 또 나간다.
    # 등록하기 전 초안에서 보낸 기록을 주문으로 옮긴 것도 이렇게 지킨다.
    'alimtalk_measurement',
    # 공유 링크(도면 · 계약서 · 묶음)를 알림톡이나 문자로 보낸 기록. kakao_alimtalk.record_share_history 만 쓴다.
    'alimtalk_share',
    # 네이버에서 가져온 주문의 출처와, 네이버가 알려 준 결제. 폼은 이 칸들을 보내지 않으므로 여기 없으면
    # **주문을 한 번 열어 저장하는 것만으로 소리 없이 사라진다**.
    #  · source  : 없으면 주문 고치기 화면에 네이버 원본 칸이 나오지 않고, 대시보드도 네이버 주문으로 보지 않는다.
    #  · naver   : 가져온 원본의 주문번호 등. 버리면 다시 만들 수 없다.
    #  · pricing : 추가 결제 · 다시 결제한 금액. 없어지면 돈 기록이 통째로 날아간다.
    #  · naver_linked : 네이버 원본 칸을 보일지. 직접 등록한 주문에 네이버 결제를 붙여도 출처가 네이버가 되지는
    #                   않으므로 source 와 따로 둔다. 없어지면 저장 한 번에 그 칸이 닫힌다.
    'source',
    'naver',
    'pricing',
    'naver_linked',
    # 실측 방문 체크. /api/orders/<id>/measurement-visit 만 쓴다.
    'measurement_visits',
    # 제품마다 '시공 끝'. [시공 완료] 창과 되돌리기만 쓴다.
    'item_construction_done',
)


def _merge_preserving_missing(old_value: Any, incoming_value: Any) -> Any:
    """옛 값 위에 새 값을 겹친다. 화면이 보내지 않은 칸은 남긴다."""
    if not isinstance(old_value, dict):
        return copy.deepcopy(incoming_value)
    if not isinstance(incoming_value, dict):
        return copy.deepcopy(old_value)

    merged = copy.deepcopy(old_value)
    for key, value in incoming_value.items():
        if isinstance(merged.get(key), dict) and isinstance(value, dict):
            merged[key] = _merge_preserving_missing(merged[key], value)
        else:
            merged[key] = copy.deepcopy(value)
    return merged


#: 실측일이 잡히면 자동 전진하는 출발 단계(전진 1칸만 — RECEIVED → MEASURE).
_AUTO_MEASURE_FROM_STAGES = ('RECEIVED', '주문접수')

#: 실측일 삭제 시 자동 복귀하는 출발 단계(역행 1칸만 — MEASURE → RECEIVED).
_AUTO_RECEIVED_FROM_STAGES = ('MEASURE', '실측')


def structured_measurement_date(structured_data: dict) -> str:
    """schedule.measurement.date 원문을 공백 제거해 반환한다(없으면 빈 문자열)."""
    if not isinstance(structured_data, dict):
        return ''
    schedule = structured_data.get('schedule')
    measurement = schedule.get('measurement') if isinstance(schedule, dict) else None
    if not isinstance(measurement, dict):
        return ''
    return str(measurement.get('date') or '').strip()


def _structured_orderer_name(structured_data: dict) -> str:
    """parties.orderer.name 원문을 공백 제거해 반환한다(없으면 빈 문자열)."""
    if not isinstance(structured_data, dict):
        return ''
    parties = structured_data.get('parties')
    if not isinstance(parties, dict):
        return ''
    orderer = parties.get('orderer')
    if isinstance(orderer, dict):
        return str(orderer.get('name') or '').strip()
    if isinstance(orderer, str):
        return orderer.strip()
    return ''


def _is_lahom_like_orderer(structured_data: dict) -> bool:
    """회사 기본 발주사(또는 미지정)만 실측일 삭제로 접수 복귀. 그 밖의 발주사는 MEASURE 가 기본."""
    name = _structured_orderer_name(structured_data)
    return (not name) or name == current_company().default_orderer


def should_auto_advance_to_measure(order: Order, requested_stage: str = '') -> bool:
    """접수 주문을 실측 단계로 올릴지 정한다. 단계를 바꾸지는 않는다.

    접수(RECEIVED)에서 실측(MEASURE)으로 한 칸만 올리며, 두 경우가 있다.

    1. 저장된 문서에 실측일(``schedule.measurement.date``)이 있다.
    2. 지방주문이나 자가실측이다. 실측일을 잡지 않아 1번이 될 수 없으므로, 폼의 단계 칸을 '실측'으로 고르고
       저장한 것을 올리겠다는 뜻으로 받는다.

    단계는 저장이 커밋된 뒤에 따로 바꾼다. 그래야 이벤트 · 뒷일 예약 · 판 번호가 다른 단계 바꾸기와 똑같이
    남는다. 2번도 폼 값만으로는 올라가지 않는다. 서버의 단계가 접수여야 하고 지방주문 · 자가실측인지도 서버의
    칸으로 보므로, 오래 열어 둔 화면이 아무 단계로나 옮길 수 없다.

    Args:
        order: 폼 저장이 커밋된 주문.
        requested_stage: 폼이 보낸 ``workflow.stage``(서버 값으로 되돌리기 전).

    Returns:
        실측으로 올려야 하면 True.
    """
    if not is_erp_order_record(order):
        return False
    sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    workflow = sd.get('workflow') if isinstance(sd.get('workflow'), dict) else {}
    stage_now = str(workflow.get('stage') or '').strip()
    if stage_now not in _AUTO_MEASURE_FROM_STAGES:
        return False
    if structured_measurement_date(sd):
        # 명시적 stage-override 가 방금 접수로 되돌린 건은 자동 전진 대상이 아니다.
        # 자동 전진 조건은 "실측일이 있으면"이라는 **상태** 조건이라 저장할 때마다 다시
        # 성립한다 — 표식을 안 보면 사용자가 건 역행이 폼 저장 한 번마다 취소된다.
        return not override_pins_stage(sd, stage_now)
    if normalize_main_stage(requested_stage) != 'MEASURE':
        return False
    return bool(getattr(order, 'is_regional', False) or getattr(order, 'is_self_measurement', False))


def should_auto_regress_to_received(order: Order, had_measurement_date: bool) -> bool:
    """실측일이 지워진 실측 주문을 접수로 되돌릴지 정한다. 단계를 바꾸지는 않는다.

    실측 단계이고, 저장하기 전에는 실측일이 있었는데 이번에 비운 주문만 한 칸 되돌린다. 도면 단계부터는
    건드리지 않고, 실측일 없이 실측 단계에 있는 것이 맞는 발주사의 주문도 그대로 둔다.

    Args:
        order: 폼 저장이 커밋된 주문.
        had_measurement_date: 저장하기 바로 전 서버에 실측일이 있었는지.

    Returns:
        접수로 되돌려야 하면 True.
    """
    if not had_measurement_date:
        return False
    if not is_erp_order_record(order):
        return False
    sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    if not _is_lahom_like_orderer(sd):
        return False
    workflow = sd.get('workflow') if isinstance(sd.get('workflow'), dict) else {}
    if str(workflow.get('stage') or '').strip() not in _AUTO_RECEIVED_FROM_STAGES:
        return False
    if structured_measurement_date(sd):
        return False
    return True


# shipment 하위 서버 전용 키 — 폼은 렌더하지 않고 전용 API 만 쓴다(처음엔 AS 키뿐이라 이름이 AS 였다).
_SHIPMENT_SERVER_OWNED_KEYS = (
    'as_billing', 'as_log',
    # 영업 전달 배정 3키 — AS 전달 API 만 쓴다. 폼이 stale
    # shipment 스냅샷으로 되쓰면 방금 만든 배정·택배 전환이 통째로 사라진다.
    'sales_delivery_link', 'sales_delivery_method', 'sales_delivery_parcel',
    # '별도 시공' 품목 표시 — 출고 세부 창 [저장]
    # (/api/erp/shipment/update)만 쓴다. 폼이 연 순간의 shipment 사본을 되실어 보내면 그사이 켠 표시가 되돌아간다.
    'separate_items',
    # 제품별 시공자 품목 칸 — 출고 저장 API 만 쓴다. 같은 까닭(옛 사본 되싣기).
    ITEM_WORKERS_KEY,
    # 본 시공자 칸 3개 — AS 접수 · 접수 취소만 쓴다. 같은 까닭(옛 사본 되싣기).
    MAIN_INSTALLERS_KEY, MAIN_ITEM_WORKERS_KEY, MAIN_UNTIL_KEY,
    # 제품별 상차지 — 출고 저장 API(/api/erp/shipment/update)만 쓴다. 같은 까닭(옛 사본 되싣기).
    # 도장(load_changed)도 같이 지킨다 — 폼이 옛 도장을 되실으면 이미 돌아온 바뀜이 살아난다.
    'item_load', 'load_changed', 'load_chain',
    # 물류 표시 — 보드 체크 · 본 단계 변경의 정식 전환만 쓴다.
    # 폼이 옛 사본을 되실으면 방금 닫은 '설치예정'이 되살아난다.
    'logistics_status',
)


def _force_preserve_as_server_state(old_sd: dict, structured_data: dict) -> None:
    """``shipment`` 가운데 서버만 쓰는 칸(as_billing · as_log · sales_delivery_* · separate_items)을 DB 값으로 되돌린다.

    폼은 화면을 연 때의 ``shipment`` 를 통째로 보내므로, 그대로 두면 유상으로 정한 AS 가 무상으로 돌아가고 쌓아 온
    as_log 줄이 사라진다. 특히 AS 접수 창은 접수하자마자 주문서를 저장해서, 막지 않으면 방금 적은 접수 줄이
    바로 없어진다. DB 에 값이 없으면 폼이 보낸 값도 쓰지 않는다.
    """
    if not isinstance(old_sd, dict) or not isinstance(structured_data, dict):
        return
    new_shipment = structured_data.get('shipment')
    if not isinstance(new_shipment, dict):
        return
    old_shipment = old_sd.get('shipment')
    if not isinstance(old_shipment, dict):
        old_shipment = {}
    for key in _SHIPMENT_SERVER_OWNED_KEYS:
        old_value = old_shipment.get(key)
        # dict/list 뿐 아니라 스칼라(예: sales_delivery_method='parcel')도 보존한다 —
        # 컨테이너만 보존하면 문자열 서버 전용 키가 폼 저장마다 조용히 지워진다.
        if old_value is not None:
            new_shipment[key] = copy.deepcopy(old_value)
        else:
            new_shipment.pop(key, None)


def _force_preserve_as_lifecycle(old_sd: dict, structured_data: dict) -> None:
    """``as_lifecycle`` 은 AS 주소만 바꾼다. 폼이 보낸 옛 값으로 덮거나 빼지 않는다.

    AS 접수 창은 접수하자마자 주문서를 저장한다. 폼의 문서는 화면을 연 때의 것이라 이 칸이 없거나 지난번에 끝난
    AS 가 들어 있어, 막지 않으면 방금 접수한 AS 가 저장 한 번에 사라진다.
    """
    if not isinstance(old_sd, dict) or not isinstance(structured_data, dict):
        return
    old_life = old_sd.get("as_lifecycle")
    if isinstance(old_life, dict):
        structured_data["as_lifecycle"] = copy.deepcopy(old_life)
    else:
        structured_data.pop("as_lifecycle", None)


def preserve_operational_structured_state(old_sd: dict, structured_data: dict) -> None:
    """주문서를 통째로 저장할 때, 화면에 없는 진행 기록을 지우지 않고 남긴다."""
    if not isinstance(old_sd, dict) or not isinstance(structured_data, dict):
        return

    for key in _OPERATIONAL_TOP_LEVEL_KEYS:
        if key not in structured_data and key in old_sd:
            structured_data[key] = copy.deepcopy(old_sd.get(key))

    # 'parties' 는 폼이 렌더하는 키(customer.name/phone·orderer.name·manager.name)만 보내고
    # 나머지는 payload 에 아예 없다. 통째 대입이면 수집이 채운 값(대리주문 주문자 전화,
    # 보조 연락처)이 주문을 한 번 열어 저장하는 것만으로 지워진다. 키가 오면 덮고, 안 오면 남긴다.
    # ``schedule`` 도 같다. PC 폼은 ``{measurement, construction}`` 만 조립해 보내므로
    # (erp-order-shared.js) 병합하지 않으면 ``schedule.as_visit`` 이 사라진다. 폼은
    # measurement/construction 의 date·time 키를 항상 보내므로(빈 문자열 포함) 값 비우기는 그대로 동작한다.
    for key in ('workflow', 'assignments', 'shipment', 'meta', 'parties', 'schedule'):
        old_value = old_sd.get(key)
        incoming_value = structured_data.get(key)
        if isinstance(old_value, dict):
            if isinstance(incoming_value, dict):
                structured_data[key] = _merge_preserving_missing(old_value, incoming_value)
            elif key not in structured_data or incoming_value in (None, ''):
                structured_data[key] = copy.deepcopy(old_value)

    if 'quests' not in structured_data and old_sd.get('quests') is not None:
        structured_data['quests'] = copy.deepcopy(old_sd.get('quests'))

    # 도면(이력까지) · 도면 담당 · quest · 고객 확인은 project_structured_form 의 lock_server_owned_keys 가
    # 폼 값과 상관없이 서버 값으로 되돌린다.
    # 폼을 저장해도 단계는 바뀌지 않게 서버 값으로 되돌린다. AS 주소만 바꾸는 칸(as_billing · as_log ·
    # as_lifecycle)도 폼의 옛 값이 덮지 못하게 서버 값으로 되돌린다.
    pin_form_stage_to_server(old_sd, structured_data)
    _force_preserve_as_server_state(old_sd, structured_data)
    _force_preserve_as_lifecycle(old_sd, structured_data)
