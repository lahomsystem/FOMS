"""현황판 목록의 한 줄을 만들고 거르고 줄 세운다."""

from __future__ import annotations

import datetime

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
from foms.services.orders.board_state_display import build_board_state
from foms.services.orders.manager_names import manager_label_from_parties
from foms.services.orders.state_axes import erp_row_is_on_hold
from foms.services.partners.schedule_request import pending_request, request_text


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
    enriched = []
    for o in page_orders:
        sd = page_sds[o.id]
        cnt = att_counts.get(o.id, 0)
        stage = _erp_get_stage(o, sd)
        alerts = _erp_alerts(o, sd, cnt)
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
            'product_subtitle': product_subtitle_from_sd(sd),
            'role_assignees': resolve_order_role_assignees(sd, order=o, user_map=user_map),
        })
    return enriched


def _filter_dashboard_orders(orders, f_has_alert, f_alert_type, f_team, is_admin, focus_order_id) -> list:
    """페이징된 주문을 알림 · 팀 · 검색 카드 딥링크 기준으로 거르고 화면 줄 값 목록으로 돌려준다(erp_dashboard 에서 떼어 낸 토막)."""
    filtered = []
    for o in orders:
        sd = _ensure_dict(o.structured_data)
        stage = _erp_get_stage(o, sd)
        alerts = _erp_alerts(o, sd, 0)

        # 검색 카드 딥링크 단건은 alert/team 필터와 무관하게 항상 통과시킨다.
        is_focus_row = bool(focus_order_id and o.id == focus_order_id)

        if f_has_alert == '1' and not is_focus_row:
            if not (alerts.get('urgent') or alerts.get('drawing_overdue') or alerts.get('measurement_d4') or alerts.get('construction_d3') or alerts.get('production_d2')):
                continue
        if f_alert_type and not is_focus_row:
            if f_alert_type == 'urgent' and not alerts.get('urgent'):
                continue
            elif f_alert_type == 'measurement_d4' and not alerts.get('measurement_d4'):
                continue
            elif f_alert_type == 'construction_d3' and not alerts.get('construction_d3'):
                continue
            elif f_alert_type == 'production_d2' and not alerts.get('production_d2'):
                continue
            elif f_alert_type == 'drawing_overdue' and not alerts.get('drawing_overdue'):
                continue

        # --- C: f_team 인메모리 2차 확인 (CS 오버라이드 보완) ---
        if f_team and not is_admin and not is_focus_row:
            stage_code = STAGE_NAME_TO_CODE.get(stage, stage)
            if stage_code in ('MEASURE', 'CONFIRM'):
                orderer_name = (((sd or {}).get("parties") or {}).get("orderer") or {}).get("name") or ""
                is_lahom = "라홈" in orderer_name.strip()
                if is_lahom:
                    if f_team not in ('CS', 'MEASURE'):
                        continue
                else:
                    if f_team not in ('SALES', 'MEASURE'):
                        continue

        filtered.append({
            '_order': o,
            '_sd': sd,
            'stage': stage,
            'alerts': alerts,
        })
    return filtered


def _sort_dashboard_rows(filtered, f_sort, f_sort_dir, f_risk) -> list:
    """페이지 안 표시 순서를 정렬해 돌려준다(erp_dashboard 에서 떼어 낸 토막)."""
    _header_sort_attr = {
        'measure_date': 'erp_measurement_date',
        'construction_date': 'erp_construction_date',
    }.get(f_sort)
    if _header_sort_attr:
        # 컬럼 헤더 정렬(실측일/시공일): 페이지 내 표시 순서를 SQL order_by와 동일하게 맞춘다
        # (빈 날짜는 항상 뒤, 동률은 최신 주문 먼저).
        def _header_sort_value(item: dict) -> str:
            return str(getattr(item['_order'], _header_sort_attr, None) or '')

        filtered.sort(key=lambda item: -item['_order'].id)
        dated = [item for item in filtered if _header_sort_value(item)]
        undated = [item for item in filtered if not _header_sort_value(item)]
        dated.sort(key=_header_sort_value, reverse=(f_sort_dir == 'desc'))
        filtered = dated + undated
    elif f_risk:
        # P1 트리아지: 페이지 내 표시도 마감/정체 오름차순으로 고정(SQL 정렬과 일치).
        def _risk_triage_key(item: dict):
            o = item['_order']
            if f_risk in ('construction_unready', 'balance_due'):
                return (str(o.erp_construction_date or '9999-99-99'), -o.id)
            if f_risk == 'measure_unassigned':
                return (str(o.erp_measurement_date or '9999-99-99'), -o.id)
            if f_risk == 'drawing_stalled':
                return ((o.erp_stage_updated_at or datetime.datetime.max).isoformat(), -o.id)
            return (str(o.id),)

        filtered.sort(key=_risk_triage_key)
    elif f_sort == 'schedule':
        def _schedule_sort_key(item: dict) -> str:
            schedule = (item.get('_sd') or {}).get('schedule') or {}
            md = (schedule.get('measurement') or {}).get('date') or '9999-99-99'
            cd = (schedule.get('construction') or {}).get('date') or '9999-99-99'
            return min(str(md), str(cd))

        filtered.sort(key=_schedule_sort_key)
    elif f_sort == 'amount':
        def _amount_sort_key(item: dict) -> int:
            sd = item.get('_sd') or {}
            total = 0
            for it in sd.get('items') or []:
                if not isinstance(it, dict):
                    continue
                raw = it.get('price') or it.get('amount') or 0
                try:
                    total += int(str(raw).replace(',', '').strip() or 0)
                except (TypeError, ValueError):
                    continue
            return total

        filtered.sort(key=_amount_sort_key, reverse=True)
    else:
        filtered.sort(key=lambda item: item['_order'].id, reverse=True)
    return filtered
