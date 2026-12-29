"""ERP 주문 대시보드 DTO 조립 (Batch 2 orders 구조-추출, 동작 보존).

이미 필터·정렬된 page_orders를 템플릿 표시용 dict 리스트로 조립한다.
필터링/정렬/카운트 결정은 하지 않는다(순수 표시 매핑). 캐시 대상 아님.
원본은 `erp_dashboard()` 라우트의 enriched 루프였고 verbatim 이전한다.
"""
from __future__ import annotations

from foms.services.erp_display import _erp_get_stage, _erp_alerts, _erp_has_media
from foms.services.orders.state_axes import erp_row_is_on_hold
from foms.services.order_hold.listing import can_change_in_list, hold_row, settle_alerts
from foms.services.erp_policy import (
    STAGE_NAME_TO_CODE,
    DEFAULT_OWNER_TEAM_BY_STAGE,
    recommend_owner_team,
)
from foms.services.erp_quest_display import build_current_quest_payload, resolve_order_role_assignees
from foms.services.erp_mobile_order_display import (
    product_subtitle_from_sd,
    resolve_manager_phone_for_queue,
    stage_badge_label,
    stage_badge_modifier,
)
from foms.services.estimate_service import build_measurement_manager_phone_map
from foms.services.orders.board_state_display import build_board_state
from foms.services.auth.partner_scope import partner_mark_name
from foms.services.partners.schedule_request import pending_request, request_text
from foms.services.integrations.naver_commerce.constants import SOURCE_MARKER
from foms.services.orders.manager_names import manager_label_from_parties


def build_orders_row_dtos(page_orders, page_sds, att_counts, user_map, current_user,
                          unassigned_intake_ids=None, production_run_ids=None):
    """page_orders를 템플릿 표시용 row dict 리스트로 조립 (구 route enriched 루프).

    Args:
        page_orders: 표시 대상 Order 객체 리스트(이미 필터/정렬됨).
        page_sds: order_id -> structured_data dict.
        att_counts: order_id -> 첨부 수.
        user_map: user_id -> name (담당자명 해석).
        current_user: 퀘스트 페이로드용 현재 사용자.
        unassigned_intake_ids: 미배정 보류함이 아직 owner 인 주문 id 집합
            (:func:`~foms.services.orders.dashboard_read_model.compute_unassigned_intake_order_ids`).
            미지정이면 뱃지 없음 — 기존 호출자 동작 보존.
            주문담당자(``parties.manager.name``)가 적혀 있으면 이 집합에 들어 있어도
            뱃지를 걷는다 — 화면 '담당' 칸이 읽는 값이 곧 배정 표시이기 때문이다.
        production_run_ids: current 생산 run 이 있는 주문 id 집합(제작중 판정).

    Returns:
        list[dict]: 원본 enriched와 동일 구조 + ``is_unassigned_intake``.
    """
    unassigned_ids = unassigned_intake_ids or set()
    run_ids = production_run_ids or set()
    # N+1 제거: 행마다 resolve_manager_phone_for_queue가 load_erp_shipment_settings를
    # 재조회(=행당 SELECT system_settings)하던 것을, 출고 설정 실측담당자 연락처 map을
    # 요청당 1회 로드해 전달한다(construction/production DTO와 동일 배치 패턴).
    manager_phone_map = build_measurement_manager_phone_map()
    can_change_hold = can_change_in_list(current_user)
    enriched = []
    for o in page_orders:
        sd = page_sds[o.id]
        cnt = att_counts.get(o.id, 0)
        stage = _erp_get_stage(o, sd)
        alerts = settle_alerts(_erp_alerts(o, sd, cnt), sd, o.status)
        has_media = _erp_has_media(o, cnt)
        stage_key = stage if isinstance(stage, str) else ''
        stage_code = STAGE_NAME_TO_CODE.get(stage_key, stage_key)
        quest_payload = build_current_quest_payload(
            sd=sd,
            stage=stage,
            stage_code=stage_code,
            order=o,
            current_user=current_user,
            user_map=user_map,
        )
        responsible_team = DEFAULT_OWNER_TEAM_BY_STAGE.get(stage_code, None)
        if stage_code in ("MEASURE", "CONFIRM"):
            orderer_check = (((sd.get("parties") or {}).get("orderer") or {}).get("name") or "").strip()
            if orderer_check and "라홈" in orderer_check:
                responsible_team = 'CS'

        parties = sd.get('parties') or {}
        site = sd.get('site') or {}
        schedule = sd.get('schedule') or {}
        # '담당' 칸이 실제로 읽는 값 = ERP 주문담당자(structured_data.parties.manager.name).
        # 뱃지 판정도 같은 값을 봐야 한다 — 사람이 담당자를 적어 넣었는데 보류함이 아직
        # owner 라는 이유로 '담당 미지정' 이 뜨면, 화면은 적어둔 이름을 가려버린다.
        manager_name = manager_label_from_parties(parties)  # MULTI-MGR-01: 담당자 전체
        enriched.append({
            'id': o.id,
            # 접수 큐 필터(status)·접수일 표시(파생값, 신규 쿼리 없음).
            'status': getattr(o, 'status', '') or '',
            'received_date': getattr(o, 'received_date', '') or '',
            'is_erp_order': o.is_erp_order,
            'is_self_measurement': getattr(o, 'is_self_measurement', False),
            'is_regional': getattr(o, 'is_regional', False),
            'structured_data': sd,
            'customer_name': (parties.get('customer') or {}).get('name') or '-',
            'phone': (parties.get('customer') or {}).get('phone') or '-',
            'address': site.get('address_full') or site.get('address_main') or '-',
            'measurement_date': (schedule.get('measurement') or {}).get('date'),
            'construction_date': (schedule.get('construction') or {}).get('date'),
            'manager_name': manager_name or '-',
            # 수집 주문이 보류함 owner 를 그대로 달고 있고, 주문담당자도 아직 빈 상태.
            'is_unassigned_intake': o.id in unassigned_ids and not manager_name,
            # 판매채널 출처 마크(A안)의 판정 축. 출처 하나로만 정한다 —
            # naver_linked 는 ERP 주문에 네이버 재결제를 붙인 경우도 참이라 출처가 아니다.
            'channel_source': 'NAVER' if sd.get('source') == SOURCE_MARKER else None,
            # PARTNER-02: 외부 협력사 주문 표식(협력사 이름). 협력사 주문이 아니면 None.
            'partner_name': partner_mark_name(o, sd),
            # 협력사 희망 시공일(우리 시공일 확정 전만) — 시공일 칸 아래 "확정 대기" 한 줄.
            'partner_requested_construction': (
                request_text(pending_request(sd, stage_code)) if getattr(o, 'partner_org_id', None) else ''
            ),
            'manager_phone': resolve_manager_phone_for_queue(
                parties, order=o, manager_phone_map=manager_phone_map
            ),
            'orderer_name': (parties.get('orderer') or {}).get('name') or None,
            'owner_team': responsible_team,
            'stage': stage,
            'stage_code': stage_code,
            'alerts': alerts,
            'has_media': has_media,
            'attachments_count': cnt,
            'recommended_owner_team': recommend_owner_team(sd) or None,
            'current_quest': quest_payload,
            'board_state': build_board_state(
                o, sd, stage_code, has_current_run=o.id in run_ids, current_quest=quest_payload
            ),
            'stage_badge_modifier': stage_badge_modifier(stage),
            'stage_badge_label': stage_badge_label(stage),
            # 단계 배지 옆 '보류' 표(PC 표 · 태블릿 표 · 폰 목록 카드 — 사장님 답 2026-11-29). 이미 읽은 칸만(쿼리 0).
            'is_on_hold': erp_row_is_on_hold(o, stage_code),
            # 보류 표 · 까닭 · 단추. 보류 스위치가 꺼져 있으면 None 이고 위의 is_on_hold 만 쓴다.
            'hold': hold_row(o, sd, can_change_hold),
            'product_subtitle': product_subtitle_from_sd(sd),
            'role_assignees': resolve_order_role_assignees(sd, order=o, user_map=user_map),
        })
    return enriched
