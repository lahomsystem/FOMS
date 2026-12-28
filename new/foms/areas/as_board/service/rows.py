"""AS 목록의 한 줄에 보일 값을 채운다."""

from __future__ import annotations

import datetime
import time
from dataclasses import dataclass
from typing import Any

from foms.areas.as_board.queries.photos import (
    as_thumb_enabled,
    batch_resolve_as_compare_photos,
    batch_resolve_as_thumbnail_urls,
    orders_with_as_photos,
)
from foms.areas.as_board.service.dates import as_visit_dday, build_as_mobile_date_view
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


def as_stage_badge_modifier(*, status: str, as_pending: bool) -> str:
    """AS 줄의 단계 표식에 붙일 CSS 꼬리.

    Args:
        status: 주문 상태 값(``AS_RECEIVED`` · ``AS_COMPLETED`` 등).
        as_pending: 방문일 미결 표시가 켜졌는지.

    Returns:
        ``--cs`` 또는 ``--completed``.
    """
    if status == "AS_COMPLETED":
        return "--completed"
    return "--cs"


def _normalize_construction_worker_names(value):
    """옛 글자 꼴과 지금 목록 꼴 어느 쪽이든, 보일 시공자 이름만 겹치지 않게 모은다."""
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


@dataclass(frozen=True)
class _PagePhotos:
    """한 쪽의 줄들이 쓸 사진. 줄마다 묻지 않으려고 미리 한 번에 읽어 둔다."""

    order_ids: set[int]
    thumb_on: bool
    thumb_urls: dict[int, str | None]
    compare: dict[int, dict[str, list]]


@dataclass
class _RecordTimes:
    """기록 글을 다듬고 묶는 데 걸린 시간의 합(초)."""

    sanitize: float = 0.0
    timeline: float = 0.0


def _load_page_photos(rows: Any, db: Any, *, mobile_v2_active: bool) -> _PagePhotos:
    """줄들의 사진 여부 · 작은 그림 · 견줄 사진을 한 번에 읽는다."""
    order_ids = [r.id for r in rows]
    with phase("rd_attach_q"):
        photo_order_ids = orders_with_as_photos(order_ids, db)
    thumb_on = as_thumb_enabled(mobile_v2_active=mobile_v2_active)
    with phase("rd_thumbs"):
        thumb_urls = batch_resolve_as_thumbnail_urls(order_ids, db) if order_ids else {}
    # 견줄 사진은 새 모바일 화면(태블릿 가로)에서만 그리므로 그때만 더 읽는다.
    compare = batch_resolve_as_compare_photos(rows, db) if (mobile_v2_active and order_ids) else {}
    return _PagePhotos(photo_order_ids, thumb_on, thumb_urls, compare)


def _fill_photos(r: Any, photos: _PagePhotos) -> None:
    """사진 단추 색 · 작은 그림 · 전후 견줄 사진."""
    r.has_as_photos = r.id in photos.order_ids
    r.as_thumb_enabled = photos.thumb_on
    r.thumbnail_url = photos.thumb_urls.get(r.id) if photos.thumb_on else None
    pair = photos.compare.get(r.id) or {"before": [], "after": []}
    r.as_before_photos = pair["before"]
    r.as_after_photos = pair["after"]


def _fill_shipment_marks(r: Any, shipment: dict) -> None:
    """미결 · 비용 · 도면 · 영업 택배 표시와 시공자 이름, 단계 표식."""
    r.as_pending = shipment.get('as_pending') is True
    billing = shipment.get('as_billing')
    r.as_billing_badge = as_billing_badge_kind(billing)
    # 비용 종류와 판정 글은 목록에는 안 보이지만, 타임라인 머리가 같은 줄 값을 읽는다.
    r.as_billing_type = str((billing or {}).get('type') or 'free') if isinstance(billing, dict) else 'free'
    r.as_billing_state_text = as_billing_state_text(billing)
    r.has_as_blueprint = shipment.get('as_blueprint') is True
    # 'AS도면' 칸 옆 상태 글. 체크 칸은 약식 도면이 있다는 뜻이라 이것과 따로다.
    r.as_drawing_state = as_drawing_status_view(r.structured_data)
    # [도면팀 부탁] 단추: 시공이 끝난 주문 · 열린 AS 접수 · 열린 AS 도면 없음.
    r.as_drawing_can_request = as_drawing_can_request(r)
    r.is_sales_delivery = shipment.get('sales_delivery') is True
    r.construction_workers = _normalize_construction_worker_names(shipment.get('construction_workers'))
    r.construction_workers_text = ', '.join(r.construction_workers)
    r.stage_badge_modifier = as_stage_badge_modifier(status=str(r.status or ""), as_pending=bool(r.as_pending))


def _fill_record_summary(r: Any, shipment: dict, times: _RecordTimes) -> None:
    """다듬은 AS 내용과 기록 요약. 다듬은 글을 넘겨 같은 글을 두 번 다듬지 않는다."""
    started = time.perf_counter()
    r.as_content_html = sanitize_as_content_html(shipment.get('as_content'))
    sanitized = time.perf_counter()
    r.as_timeline_view = build_as_timeline_view(
        r.structured_data,
        sanitized=(r.as_content_html, sanitize_as_content_html(shipment.get('as_content_2'))),
    )
    apply_timeline_cell_text(r.as_timeline_view)
    times.sanitize += sanitized - started
    times.timeline += time.perf_counter() - sanitized


def _fill_dates(r: Any, today: datetime.date) -> None:
    """방문일까지 남은 날수, 모바일 카드의 날짜 글, 방문 시각과 가능한 시간."""
    # 미결 뒤 다시 잡지 않은 건은 폰처럼 '날짜 미정' — 읽어 온 방문일을 비운다(정렬 · 거르기는 SQL 그대로).
    if getattr(r, "as_visit_date", None) and not round_visit_date(r.structured_data):
        r.as_visit_date = None
    r.as_visit_dday = as_visit_dday(getattr(r, "as_visit_date", None), today)
    r.as_date_view = build_as_mobile_date_view(
        received=getattr(r, "as_received_date", None),
        visit=getattr(r, "as_visit_date", None),
        completed=getattr(r, "as_completed_date", None),
        today=today,
    )
    schedule = r.structured_data.get("schedule") or {}
    visit = (schedule.get("as_visit") or {}) if isinstance(schedule, dict) else {}
    r.as_visit_time = str(visit.get("time") or "").strip()
    availability = visit.get("availability")
    r.as_availability = availability if isinstance(availability, dict) and availability else None
    r.as_availability_label = as_availability_label(r.as_availability)


def _fill_cycle_and_people(r: Any) -> None:
    """몇 번째 AS 건인지, 본 시공자는 누구인지, 직접 끝낸 기사님은 누구인지."""
    # 건 번호는 project_as_cycle_row 한 곳에서만 센다. 화면마다 따로 세면 PC 표 · 카드 · 기록 창의
    # 번호가 어긋난다. as_cycle_status 는 완료일을 지울 때 무엇을 물을지 가르므로 꼭 실어야 한다.
    for name, value in project_as_cycle_row(r.structured_data).items():
        setattr(r, name, value)
    # 본 시공자는 AS 접수 전의 시공자 칸이다. AS 기사는 지금 시공자 칸(construction_workers)이다.
    r.as_main_names = main_names(r.structured_data)
    # 기사님이 직접 끝낸 건의 "○○ 처리" 글에 쓸 이름. 사무실에서 끝냈으면 빈 값이다.
    r.as_done_by = str((installer_done_entry(r.structured_data) or {}).get("by") or "").strip()


def _fill_rows(rows: Any, photos: _PagePhotos, today: datetime.date) -> None:
    """줄마다 표시 값을 채우고 걸린 시간을 남긴다. 이미 읽은 값만 써서 DB 에 더 묻지 않는다."""
    times = _RecordTimes()
    started = time.perf_counter()
    for r in rows:
        shipment = r.structured_data.get('shipment') or {}
        _fill_photos(r, photos)
        _fill_shipment_marks(r, shipment)
        _fill_record_summary(r, shipment, times)
        _fill_dates(r, today)
        _fill_cycle_and_people(r)
    record_phase("rd_loop", (time.perf_counter() - started) * 1000)
    # 다듬은 글은 기억해 두므로 평소에는 0 에 가깝다. 크면 기억이 비었거나 내용이 자주 바뀐 것이다.
    record_phase("rd_sanitize", times.sanitize * 1000)
    record_phase("rd_timeline", times.timeline * 1000)


def apply_as_dashboard_row_display_fields(rows, db, *, mobile_v2_active, viewer=None):
    """AS 대시보드 rows에 표시 필드를 바로 채운다.

    structured_data 정규화 + ERP 표시 필드 + AS 사진 보유/대기/도면/영업택배 플래그 +
    시공자 목록 + AS 내용 HTML(+notes 폴백) + 썸네일 + 단계 배지 + 기준 일정 드리프트 +
    AS 건(cycle) 표식 5키(``cycle_view.project_as_cycle_row``)를 채운다. 캐시 아님.

    Args:
        rows: 현재 페이지 Order 객체 리스트.
        db: SQLAlchemy 세션.
        mobile_v2_active: ERP mobile v2 cohort 활성 여부(썸네일 게이트).
        viewer: 화면을 보는 사람 — 켜진 프리랜서면 행이 가리키는 다른 주문(기준 일정 · 전달 배정)을 읽기
            판정으로 거른다. None 이거나 프리랜서가 아니면 지금과 같다.

    Returns:
        상단 배너 요약 dict(`apply_schedule_link_drift_fields` 반환값 그대로 —
        `count`/`chips`/`overflow`). 단건 렌더 호출부(카드 상세·타임라인 fragment)는
        배너를 그리지 않으므로 이 값을 버려도 된다.
    """
    with phase("rd_normalize"):
        for r in rows:
            r.structured_data = _ensure_dict(r.structured_data)  # type: ignore[assignment]
        apply_erp_display_fields_to_orders(rows)
    _fill_rows(rows, _load_page_photos(rows, db, mobile_v2_active=mobile_v2_active), get_today_kst())
    with phase("rd_drift"):
        banner = apply_schedule_link_drift_fields(rows, db, viewer=viewer)
    # 영업 전달 요약 숫자를 여기서 세어 함께 나른다. 템플릿이 다시 세면 칸의 상태와 숫자가 어긋난다.
    with phase("rd_sales_delivery"):
        banner["sales_delivery_summary"] = apply_sales_delivery_display_fields(rows, db, viewer=viewer)
    return banner
