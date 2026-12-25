"""AS 목록의 한 줄에 보일 값을 채운다."""

from __future__ import annotations

import time

from foms.areas.as_board.queries.photos import (
    as_thumb_enabled,
    batch_resolve_as_compare_photos,
    batch_resolve_as_thumbnail_urls,
)
from foms.areas.as_board.service.dates import _as_visit_dday, build_as_mobile_date_view
from foms.areas.as_board.service.link_drift import apply_schedule_link_drift_fields
from foms.areas.as_board.service.sales_delivery_view import apply_sales_delivery_display_fields
from foms.areas.as_visits.service.availability import as_availability_label
from foms.areas.as_visits.service.billing_text import (
    apply_timeline_cell_text,
    as_billing_badge_kind,
    as_billing_state_text,
)
from foms.areas.as_visits.service.content import sanitize_as_content_html
from foms.areas.as_visits.service.cycle_view import project_as_cycle_row
from foms.areas.as_visits.service.log_view import build_as_timeline_view
from foms.areas.as_visits.service.round_visit import round_visit_date
from foms.services.common.ept_b7_profile import phase, record_phase
from foms.services.erp_display import _ensure_dict, apply_erp_display_fields_to_orders, get_today_kst
from foms.services.orders.as_drawing_views import (
    can_request as as_drawing_can_request,
    status_view as as_drawing_status_view,
)
from foms.services.orders.as_installer_done import installer_done_entry
from foms.services.shipment.main_installers import main_names
from models import OrderAttachment


def as_stage_badge_modifier(*, status: str, as_pending: bool) -> str:
    """Return v1.1 stage badge CSS modifier for an AS row.

    Args:
        status: Order status code (e.g. ``AS_RECEIVED``, ``AS_COMPLETED``).
        as_pending: Whether the row is marked pending on visit date.

    Returns:
        Modifier suffix such as ``--cs`` or ``--completed``.
    """
    if status == "AS_COMPLETED":
        return "--completed"
    return "--cs"


def _normalize_construction_worker_names(value):
    """Return display-ready construction worker names from legacy or ERP payloads."""
    if isinstance(value, list):
        raw_values = value
    else:
        raw_values = str(value or '').replace('\n', ',').split(',')

    workers = []
    for item in raw_values:
        if isinstance(item, dict):
            raw_name = item.get('name') or item.get('text') or item.get('value') or ''
        else:
            raw_name = item
        name = str(raw_name or '').strip()
        if name and name not in workers:
            workers.append(name)
    return workers


def apply_as_dashboard_row_display_fields(rows, db, *, mobile_v2_active, viewer=None):
    """AS 대시보드 rows에 표시 필드를 in-place 보강 (구 erp_as_dashboard 표시 블록). 동작 보존.

    structured_data 정규화 + ERP 표시 필드 + AS 사진 보유/대기/도면/영업택배 플래그 +
    시공자 목록 + AS 내용 HTML(+notes 폴백) + 썸네일 + 단계 배지 + 기준 일정 드리프트 +
    AS 건(cycle) 표식 5키(as_cycle_view 투영)를 채운다. 캐시 아님.
    batch_resolve_as_thumbnail_urls / as_thumb_enabled 동작은 변경하지 않는다.

    Args:
        rows: 현재 페이지 Order 객체 리스트.
        db: SQLAlchemy 세션.
        mobile_v2_active: ERP mobile v2 cohort 활성 여부(썸네일 게이트).
        viewer: 화면을 보는 사람 — 켜진 프리랜서면 행이 가리키는 다른 주문(기준 일정 · 전달 배정)을 읽기
            판정으로 거른다(FCOMM-01 §6.3 겹 3). None 이거나 프리랜서가 아니면 지금과 같다.

    Returns:
        상단 배너 요약 dict(`apply_schedule_link_drift_fields` 반환값 그대로 —
        `count`/`chips`/`overflow`). 단건 렌더 호출부(카드 상세·타임라인 fragment)는
        배너를 그리지 않으므로 이 값을 버려도 된다.
    """
    with phase("rd_normalize"):
        for r in rows:
            r.structured_data = _ensure_dict(r.structured_data)  # type: ignore[assignment]
        apply_erp_display_fields_to_orders(rows)
    # AS 카테고리 첨부가 있는 주문 ID 집합 (버튼 색상: 있음=파란색, 없음=분홍 파스텔)
    order_ids = [r.id for r in rows]
    as_photo_order_ids = set()
    with phase("rd_attach_q"):
        if order_ids:
            as_with_photos = db.query(OrderAttachment.order_id).filter(
                OrderAttachment.order_id.in_(order_ids),
                OrderAttachment.category == 'as'
            ).distinct().all()
            as_photo_order_ids = {x[0] for x in as_with_photos}
    thumb_flag = as_thumb_enabled(mobile_v2_active=mobile_v2_active)
    with phase("rd_thumbs"):
        thumb_urls = batch_resolve_as_thumbnail_urls(order_ids, db) if order_ids else {}
    # 태블릿 가로 대조 표면(전/후 사진)은 모바일 v2 코호트에서만 렌더 → 코호트일 때만 추가 배치 쿼리.
    compare_photos = (
        batch_resolve_as_compare_photos(rows, db)
        if (mobile_v2_active and order_ids)
        else {}
    )
    _today = get_today_kst()
    # 진단(EPT-B7): 행 루프의 두 축(HTML sanitize·타임라인 조립)을 누적 계측한다.
    # sanitize 는 LRU 메모이즈라 웜에서 rd_sanitize=0 이 정상 — 0 이 아니면 캐시가
    # 식었거나(재배포·워커 교체) 내용이 자주 바뀐다는 신호다. 행당 perf_counter 2회로
    # 비용은 요청당 0.05ms 미만이라 상시 유지한다.
    _t_sanitize = 0.0
    _t_timeline = 0.0
    _t_loop0 = time.perf_counter()
    for r in rows:
        r.has_as_photos = r.id in as_photo_order_ids
        shipment = r.structured_data.get('shipment') or {}
        r.as_pending = shipment.get('as_pending') is True
        _billing = shipment.get('as_billing')
        r.as_billing_badge = as_billing_badge_kind(_billing)
        # 타임라인 헤더(판정 표시 + 변경 버튼)용. 목록엔 안 쓰이지만 세 표면이 같은 행 보강을
        # 거치므로 여기서 한 번만 계산한다(문자열 조립뿐, 신규 쿼리 0).
        r.as_billing_type = str((_billing or {}).get('type') or 'free') if isinstance(_billing, dict) else 'free'
        r.as_billing_state_text = as_billing_state_text(_billing)
        r.has_as_blueprint = shipment.get('as_blueprint') is True
        # 완료 주문 AS 도면(설계서 2026-11-11-as-drawing-after-completion §4.3-5): 'AS도면' 칸 옆 상태 글 —
        # 이미 읽은 structured_data 로만(조회 0). 체크 칸 뜻(약식 도면 표시)은 그대로다.
        r.as_drawing_state = as_drawing_status_view(r.structured_data)
        # [도면팀 부탁] 단추(§4.4): 시공이 끝난 주문 · 열린 AS 접수 · 열린 AS 도면 없음.
        r.as_drawing_can_request = as_drawing_can_request(r)
        r.is_sales_delivery = shipment.get('sales_delivery') is True
        r.construction_workers = _normalize_construction_worker_names(
            shipment.get('construction_workers')
        )
        r.construction_workers_text = ', '.join(r.construction_workers)
        # as_content_html은 태블릿 가로 대조 표면(tablet_as_compare_body)이 소비하므로 유지한다.
        # T10: 2번 탭 표시필드(as_content_2_html)와 그 notes 폴백은 퇴역했다 — 탭 에디터가 사라져
        # 소비자가 0이고, 비고는 타임라인 확장/상세의 읽기 전용 '비고' 블록이 직접 렌더한다.
        _s0 = time.perf_counter()
        r.as_content_html = sanitize_as_content_html(shipment.get('as_content'))
        _s1 = time.perf_counter()
        # 타임라인 뷰(셀 요약·확장 fragment 공용). 방금 정리한 두 값을 주입해
        # legacy 앵커용 재-sanitize(행당 BeautifulSoup 파싱 2회)를 없앤다.
        r.as_timeline_view = build_as_timeline_view(
            r.structured_data,
            sanitized=(r.as_content_html, sanitize_as_content_html(shipment.get('as_content_2'))),
        )
        apply_timeline_cell_text(r.as_timeline_view)
        _t_sanitize += _s1 - _s0
        _t_timeline += time.perf_counter() - _s1
        r.as_thumb_enabled = thumb_flag
        r.thumbnail_url = thumb_urls.get(r.id) if thumb_flag else None
        r.stage_badge_modifier = as_stage_badge_modifier(
            status=str(r.status or ""),
            as_pending=bool(r.as_pending),
        )
        # 미결 뒤 다시 잡지 않은 건은 폰처럼 '날짜 미정' — 읽어 온 방문일을 비운다(정렬 · 거르기는 SQL 그대로).
        if getattr(r, "as_visit_date", None) and not round_visit_date(r.structured_data):
            r.as_visit_date = None
        r.as_visit_dday = _as_visit_dday(getattr(r, "as_visit_date", None), _today)
        # 모바일 v2 카드 날짜 표기(접수 한 줄 + 방문·완료 2단 타일). 문자열 조립뿐(신규 쿼리 0).
        r.as_date_view = build_as_mobile_date_view(
            received=getattr(r, "as_received_date", None),
            visit=getattr(r, "as_visit_date", None),
            completed=getattr(r, "as_completed_date", None),
            today=_today,
        )
        # 방문 시각(태블릿 대조 표면 방문 블록용) — 이미 로드된 structured_data 재소비(신규 쿼리 0).
        # api_as_schedule 가 schedule.as_visit.time 에 저장한다(HH:MM 문자열). 없으면 빈 문자열.
        _schedule = r.structured_data.get("schedule") or {}
        _as_visit_meta = (_schedule.get("as_visit") or {}) if isinstance(_schedule, dict) else {}
        r.as_visit_time = str(_as_visit_meta.get("time") or "").strip()
        # 방문 가능시간(평일/주말·시간대) — SSOT: services/orders/as_availability.py
        _avail = _as_visit_meta.get("availability")
        r.as_availability = _avail if isinstance(_avail, dict) and _avail else None
        r.as_availability_label = as_availability_label(r.as_availability)
        _cmp = compare_photos.get(r.id) or {"before": [], "after": []}
        r.as_before_photos = _cmp["before"]
        r.as_after_photos = _cmp["after"]
        # AS 건(cycle) 표식 5키(as_cycle_no/as_cycle_status/as_recurrence/
        # as_history_unknown/as_prev_cycle). 투영 SSOT 는 orders/as_cycle_view 하나다 —
        # 표면마다 따로 세면 PC 표·모바일 카드·차트의 건 번호가 어긋난다. 이미 로드된
        # structured_data 만 읽으므로 추가 쿼리 0(행당 dict 순회뿐).
        # as_cycle_status 는 완료일 삭제 팝업이 3케이스(완료 건 되돌리기 / 열린 건
        # 잔존 날짜 삭제 / 새 접수)를 가르는 근거라 행 dict 에 반드시 실려야 한다.
        for _cycle_key, _cycle_val in project_as_cycle_row(r.structured_data).items():
            setattr(r, _cycle_key, _cycle_val)
        # 본 시공자(AS 접수 전 시공자 칸) — 카드 · 자세히 · 재접수 시트가 같은 값을 읽는다(설계서 2026-12-22 §5.1). AS 기사 = 지금 시공자 칸(construction_workers).
        r.as_main_names = main_names(r.structured_data)
        # 기사님이 직접 끝낸 건이면 완료일 칸 아래 "○○ 처리" 글에 쓸 이름(사무실 완료는 빈 값).
        r.as_done_by = str((installer_done_entry(r.structured_data) or {}).get("by") or "").strip()
    record_phase("rd_loop", (time.perf_counter() - _t_loop0) * 1000)
    record_phase("rd_sanitize", _t_sanitize * 1000)
    record_phase("rd_timeline", _t_timeline * 1000)
    with phase("rd_drift"):
        banner = apply_schedule_link_drift_fields(rows, db, viewer=viewer)
    # 영업 전달 배정(스펙 §6.1). 요약 pill 숫자는 라우트를 고치지 않고 이 반환 dict 에
    # 얹어 템플릿까지 나른다 — 집계 구현이 파이썬 한 곳에만 있게 하려는 의도다
    # (템플릿에서 다시 세면 셀 상태와 pill 숫자가 갈라진다).
    with phase("rd_sales_delivery"):
        banner["sales_delivery_summary"] = apply_sales_delivery_display_fields(rows, db, viewer=viewer)
    return banner
