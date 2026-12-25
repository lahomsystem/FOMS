"""저장할 때 화면이 보내지 않은 값과 서버가 맡은 값을 지킨다."""

import copy
from typing import Any, Optional, Tuple

from foms.areas.order_save.queries.preserve import _pin_form_stage_to_server
from foms.areas.order_save.schemas.save import _CUSTOMER_PLACEHOLDERS, _PRODUCT_PLACEHOLDERS
from foms.services.datetime_kst import now_utc_naive
from foms.services.erp_order_flags import is_erp_order_record
from foms.services.orders.as_assignees import note_assign_on_change
from foms.services.orders.estimate_defaults import ERP_DRAFT_PLACEHOLDER_PHONE
from foms.services.orders.stage_override import normalize_main_stage, override_pins_stage
from foms.services.orders.structured_data_readers import (
    first_product_name_from_structured_data as _first_product_name_from_structured_data,
    normalize_construction_workers as _normalize_construction_workers,
)
from foms.services.shipment.item_workers import ITEM_WORKERS_KEY, is_split
from foms.services.shipment.main_installers import (
    MAIN_INSTALLERS_KEY,
    MAIN_ITEM_WORKERS_KEY,
    MAIN_UNTIL_KEY,
    keep_main_on_change,
)
from models import Order


def _missing_required_structured_fields(structured_data: dict) -> list[str]:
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
    if not customer_name or customer_name in _CUSTOMER_PLACEHOLDERS:
        missing.append('고객명')
    if not customer_phone or customer_phone == ERP_DRAFT_PLACEHOLDER_PHONE:
        missing.append('전화번호')
    if not address or address == '-':
        missing.append('주소')
    if not product_name or product_name in _PRODUCT_PLACEHOLDERS:
        missing.append('제품명')
    return missing


def _preserve_or_normalize_construction_workers(old_sd: dict, structured_data: dict,
                                                actor: Optional[Tuple[Optional[int], str]] = None) -> None:
    """Keep shipment construction workers unless the caller explicitly sends the field.

    품목마다 시공자를 나눈 주문(``shipment.item_workers`` 가 있음)이면 폼이 보낸 시공자 칸을 버리고 저장된 값(합친 목록 ·
    품목 칸)을 지킨다 — 폼은 연 순간의 합친 목록을 늘 다시 보내서, 받으면 저장 한 번에 품목 칸이 무너진다(설계서
    2026-12-04-per-item-installer §5.4 · §2.3-10 "그 칸을 잠그기", 화면 잠금은 다음 단계).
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
    # 2026-09-10 주문 5177: 폼 전체 저장 1회로 sheets·pending·versions 가 통째로
    # 사라졌고 diff 는 change_count 0 이었다. 16시간 뒤 도면 담당자가 마법사를 열자
    # GET 이 state=null 을 줘 백지가 떴고, 거기서 만든 새 시트가 저장됐다.
    # structured_form_projection.preserve_non_form_keys 가 이제 이름 없는 서버 소유
    # 키까지 일반 규칙으로 지키지만, 이 등재는 유지한다 — 이 목록이 "왜 이 키가 서버
    # 소유인지"의 문서이고, 계약 테스트가 이 블록을 문자열로 읽는다.
    'drawing_wizard',
    # 완료 주문 AS 도면 차수(서버 소유 — /api/orders/<id>/drawing/as/* 와 AS 접수만 쓴다).
    # 설계서 2026-11-11-as-drawing-after-completion §6.5: 빠지면 폼 저장 한 번에 차수가 사라진다.
    'as_drawing',
    'as_drawing_status',
    # 재시공(장 하나만 다시 만들기) 건(서버 소유 — /api/orders/<id>/remake* 만 쓴다, 설계서 2026-12-16-remake-one-item §3).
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
    # 완료 주문 AS 도면 도면방 PUSH 이력(설계서 2026-11-11-as-drawing-after-completion D4) — 원래 도면 이력과 따로.
    'channeltalk_push_as_drawing_room',
    'channeltalk_push_urgent_measure',
    # 실측 예약 안내 알림톡 이력(서버 소유 — kakao_alimtalk._record_history 만 쓴다).
    # 폼은 이 키를 렌더하지도 보내지도 않으므로 보존 목록에 없으면 **주문을 한 번 저장하는
    # 것만으로 사라진다**. 그러면 저장 직후 돌아가는 maybe_send_measure_alimtalk 의
    # _already_sent 가 이력을 못 찾아 False 가 되고, 같은 예약 안내가 고객에게 한 번 더
    # 나간다(멱등 판정이 오직 이 dict 의 dedupe_key 동일성 위에 서 있다).
    # WIZ-SEND-01 D4: 마법사 초안에서 등록 전 발송한 이력을 주문으로 승계하는 경로도
    # 같은 보존에 기댄다.
    'alimtalk_measurement',
    # 공유 링크(도면·계약서·묶음) 알림톡/문자 발송 흔적(서버 소유 — kakao_alimtalk.record_share_history
    # 만 쓴다). preserve_non_form_keys 일반 규칙으로도 살아남지만 서버 소유 키 문서로 등재한다.
    'alimtalk_share',
    # 채널 수집 provenance + 채널이 기록한 결제. 폼은 이 셋을 렌더하지도 보내지도 않는다.
    # 보존 목록에 없으면 **주문을 한 번 열어 저장하는 것만으로 조용히 사라진다** —
    # allowlist(structured_form_projection.enforce_form_allowlist)는 들어온 dict 에서
    # 낯선 키를 걷어낼 뿐, 빠진 옛 키를 되살리지 않는다(strip 목록에도 안 남아 로그가 없다).
    # 2026-08-24 스테이징 실측: 네이버 링크가 붙은 주문 9건 중 ERP 편집 흔적이 있는 5건은
    # 전부 'source' 를 잃었고, 편집이 없던 4건은 전부 남아 있었다(9/9 일치).
    #  · source  — 없으면 주문 편집 화면이 네이버 원본 도크를 아예 렌더하지 않고
    #              (foms/web/orders/edit.py), 대시보드의 채널 취급도 함께 꺼진다
    #              (foms/services/orders/dashboard_read_model.py).
    #  · naver   — 수집 원본 참조(주문번호 등). 버리면 다시 만들 방법이 없다.
    #  · pricing — 붙이기가 기록한 추가결제·재결제 금액이 여기 있다. 폼 저장 한 번에
    #              돈 기록이 통째로 날아가는 자리였다(주문 4485: 1,610,780원 6건).
    #  · naver_linked — 네이버 원본 도크 렌더 게이트(constants.LINKED_MARKER_KEY).
    #              2026-08-28 부터 붙이기는 출처('source')가 아니라 이 키를 켠다 — 출처와
    #              게이트는 뜻이 다르고, ERP 에 직접 등록한 주문(예약금 건)에 재결제를
    #              붙였다고 출처가 네이버가 되지는 않기 때문이다. 여기 없으면 **편집 한 번에
    #              도크가 닫힌다** — 2026-08-24 사고와 정확히 같은 재발 경로다.
    'source',
    'naver',
    'pricing',
    'naver_linked',
    # 실측 방문 체크(서버 소유 — /api/orders/<id>/measurement-visit 만 쓴다; 폼은 렌더·전송하지 않음).
    'measurement_visits',
    # 제품마다 '시공 끝'(서버 소유 — [시공 완료] 창 · 되돌리기만 쓴다; 2026-11-21 2단계 설계서).
    'item_construction_done',
)


def _merge_preserving_missing(old_value: Any, incoming_value: Any) -> Any:
    """Deep-merge dicts so form PUTs cannot drop subtrees they do not render."""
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


def _structured_measurement_date(structured_data: dict) -> str:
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
    """라홈(또는 미지정)만 실측일 삭제로 접수 복귀. 하우드·직접입력은 MEASURE 가 기본."""
    name = _structured_orderer_name(structured_data)
    return (not name) or name == '라홈'


def _should_auto_advance_to_measure(order: Order, requested_stage: str = '') -> bool:
    """접수 건을 실측 단계로 올려야 하는지 판정한다(상태는 쓰지 않는다).

    두 경로가 있다(둘 다 출발은 RECEIVED, 목적지는 MEASURE — 전진 1칸뿐):

    1. 실측일 지정: 서버 저장본에 ``schedule.measurement.date`` 가 있으면 자동 전진한다.
    2. 지방주문·자가실측: 실측 일정을 잡지 않는 유형이라 1번 조건이 영원히 성립하지 않는다.
       이 두 유형에 한해, 폼에서 사용자가 단계를 '실측'으로 고른 저장을 전이 의사로 받는다.

    STATE-FORM-01(폼 저장 ≠ 단계 전이)을 지키기 위해 폼 저장 트랜잭션은 단계를
    건드리지 않는다. 이 함수는 커밋된 서버 저장본만 보고 조건을 판정하고, 실제 전이는
    커밋 뒤 canonical 엔진(``SET_MAIN_STAGE``)이 수행한다 — 그래야 STAGE_CHANGED 이벤트·
    outbox·version bump·receipt 가 다른 전이와 동일한 경로로 남는다.

    2번에서 폼 값을 보긴 하지만 그것만으로는 아무 단계도 열리지 않는다. 목적지는 MEASURE
    고정이고, 출발은 서버가 보관한 RECEIVED 여야 하며, 유형 판정(is_regional·
    is_self_measurement)은 서버 컬럼으로 한다. 따라서 stale 탭이 임의 단계를 밀어 넣거나
    역행·건너뛰기를 만들 수 없다.

    Args:
        order: 폼 저장이 커밋된 뒤의 대상 Order.
        requested_stage: 폼이 보낸 workflow.stage 원본(pin 되기 전 값).

    Returns:
        MEASURE 로 전진해야 하면 True.
    """
    if not is_erp_order_record(order):
        return False
    sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    workflow = sd.get('workflow') if isinstance(sd.get('workflow'), dict) else {}
    stage_now = str(workflow.get('stage') or '').strip()
    if stage_now not in _AUTO_MEASURE_FROM_STAGES:
        return False
    if _structured_measurement_date(sd):
        # 명시적 stage-override 가 방금 접수로 되돌린 건은 자동 전진 대상이 아니다.
        # 자동 전진 조건은 "실측일이 있으면"이라는 **상태** 조건이라 저장할 때마다 다시
        # 성립한다 — 표식을 안 보면 사용자가 건 역행이 폼 저장 한 번마다 취소된다.
        return not override_pins_stage(sd, stage_now)
    if normalize_main_stage(requested_stage) != 'MEASURE':
        return False
    return bool(getattr(order, 'is_regional', False) or getattr(order, 'is_self_measurement', False))


def _should_auto_regress_to_received(order: Order, had_measurement_date: bool) -> bool:
    """실측일이 지워진 실측 주문을 접수로 되돌릴지 판정한다(상태는 쓰지 않는다).

    자동 전진의 대칭. 이전에 실측일이 있었고 이번 저장에서 비워진 MEASURE 만
    1칸 복귀한다. 실제 전이는 커밋 뒤 canonical 엔진(``SET_MAIN_STAGE``)이 수행한다.
    도면 이후 단계·하우드(실측일 없이 MEASURE 가 정상)는 건드리지 않는다.

    Args:
        order: 폼 저장이 커밋된 뒤의 대상 Order.
        had_measurement_date: 저장 직전 서버에 실측일이 있었는지.

    Returns:
        RECEIVED 로 복귀해야 하면 True.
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
    if _structured_measurement_date(sd):
        return False
    return True


# shipment 하위 서버 전용 키 — 폼은 렌더하지 않고 전용 API 만 쓴다(처음엔 AS 키뿐이라 이름이 AS 였다).
_SHIPMENT_SERVER_OWNED_KEYS = (
    'as_billing', 'as_log',
    # 영업 전달 배정 3키(스펙 2026-09-09 §2.3) — AS 전달 API 만 쓴다. 폼이 stale
    # shipment 스냅샷으로 되쓰면 방금 만든 배정·택배 전환이 통째로 사라진다.
    'sales_delivery_link', 'sales_delivery_method', 'sales_delivery_parcel',
    # '별도 시공' 품목 표시(설계서 2026-12-03-separate-install-count §6 안 A) — 출고 세부 창 [저장]
    # (/api/erp/shipment/update)만 쓴다. 폼이 연 순간의 shipment 사본을 되실어 보내면 그사이 켠 표시가 되돌아간다.
    'separate_items',
    # 제품별 시공자 품목 칸(설계서 2026-12-04-per-item-installer §5.4) — 출고 저장 API 만 쓴다. 같은 까닭(옛 사본 되싣기).
    ITEM_WORKERS_KEY,
    # 본 시공자 칸 3개(설계서 2026-12-15-as-main-installer-and-as-pay) — AS 접수 · 접수 취소만 쓴다. 같은 까닭(옛 사본 되싣기).
    MAIN_INSTALLERS_KEY, MAIN_ITEM_WORKERS_KEY, MAIN_UNTIL_KEY,
    # 제품별 상차지(2026-12-07 상차지 정하기) — 출고 저장 API(/api/erp/shipment/update)만 쓴다. 같은 까닭(옛 사본 되싣기).
    # 도장(load_changed)도 같이 지킨다 — 폼이 옛 도장을 되실으면 이미 돌아온 바뀜이 살아난다.
    'item_load', 'load_changed', 'load_chain',
    # 물류 표시(설계서 2026-12-21-board-logistics-transition) — 보드 체크 · 본 단계 변경의 정식 전환만 쓴다.
    # 폼이 옛 사본을 되실으면 방금 닫은 '설치예정'이 되살아난다.
    'logistics_status',
)


def _force_preserve_as_server_state(old_sd: dict, structured_data: dict) -> None:
    """shipment 의 서버 전용 키(as_billing·as_log·sales_delivery_*·separate_items)를 DB 값으로 강제.

    폼 JS 는 shipment 를 페이지 로드 시점 스냅샷에서 통째로 복사해 보낸다. deep-merge 는
    dict 만 병합하고 나머지는 incoming 으로 교체하므로 두 키 모두 stale 스냅샷에 진다 —
    확정된 유상 판정이 무상으로 회귀했고, append-only 인 as_log 는 항목이 통째로 사라졌다.
    as_log 는 접수 모달이 register 직후 erpSaveStructured() 를 호출하는 탓에 방금 만든
    reception/system 항목이 즉시 소실되는 결정적 발현 경로를 갖는다.
    DB 에 값이 없으면 폼이 보낸 값도 채택하지 않는다(서버 전용 키).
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
    """as_lifecycle 은 AS cycle API 소관 — 폼 stale 스냅샷으로 덮거나 빼지 않는다.

    접수 모달은 register 직후 erpSaveStructured() 를 호출한다. 폼 payload 는 페이지 로드
    시점 JSONB 라 as_lifecycle 이 없거나 이전 COMPLETED cycle 이다. allowlist 에 없는
    최상위 키는 incoming 에 없으면 그대로 탈락하므로, 가드가 없으면 방금 연 RECEIVED
    cycle 이 한 번의 폼 저장으로 사라진다.
    """
    if not isinstance(old_sd, dict) or not isinstance(structured_data, dict):
        return
    old_life = old_sd.get("as_lifecycle")
    if isinstance(old_life, dict):
        structured_data["as_lifecycle"] = copy.deepcopy(old_life)
    else:
        structured_data.pop("as_lifecycle", None)


def _preserve_operational_structured_state(old_sd: dict, structured_data: dict) -> None:
    """Preserve non-form operational state during ERP order full-form saves."""
    if not isinstance(old_sd, dict) or not isinstance(structured_data, dict):
        return

    for key in _OPERATIONAL_TOP_LEVEL_KEYS:
        if key not in structured_data and key in old_sd:
            structured_data[key] = copy.deepcopy(old_sd.get(key))

    # 'parties' 는 폼이 렌더하는 키(customer.name/phone·orderer.name·manager.name)만 보내고
    # 나머지는 payload 에 아예 없다. 통째 대입이면 수집이 채운 값이 첫 저장에서 사라진다 —
    # 2026-08-20 스테이징 실측: 네이버가 보존한 parties.orderer.phone(대리주문 주문자)과
    # parties.customer.phone2(보조 연락처, 수집 주석 왈 "버리면 다시 구할 방법이 없다")가
    # 주문을 한 번 열어 저장하는 것만으로 지워졌다. 키가 오면 덮고, 안 오면 남긴다.
    # AUDIT-GAP-01(2026-08-26): ``schedule`` 합류. PC 폼은 schedule 을
    # ``{measurement, construction}`` 만 조립해 보내는데(erp-order-shared.js) 이 목록에
    # 없어서, **AS 주문을 ERP 폼으로 한 번 저장할 때마다 ``schedule.as_visit`` 이 통째로
    # 사라졌다** — 고객과 약속한 AS 방문일·시간·가능시간대가 흔적 없이 증발했다.
    # 폼이 measurement/construction 의 date·time 키를 **항상** 보내므로(빈 문자열 포함)
    # 값 비우기는 그대로 동작하고, 폼이 렌더하지 않는 as_visit 만 보존된다.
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

    # 도면 축(이력 포함)·도면 배정·퀘스트·고객확인은 project_structured_form 의
    # lock_server_owned_keys 가 폼 값과 무관하게 서버값으로 고정한다(도면 결함 2차 M1).
    # 폼 저장의 암묵 전이 0(STATE-FORM-01): 단계는 서버값으로 고정하고, AS 전용 API 소관
    # 키(as_billing·as_log·as_lifecycle)는 폼 스냅샷이 되돌리지 못하게 서버값으로 되돌린다.
    _pin_form_stage_to_server(old_sd, structured_data)
    _force_preserve_as_server_state(old_sd, structured_data)
    _force_preserve_as_lifecycle(old_sd, structured_data)
