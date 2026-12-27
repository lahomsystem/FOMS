"""AS 저장 뒤에 함께 하는 일(목록 캐시 비우기 · 감사 기록 · 도면 차수 열기 · 사진 묶기)."""

import logging
from typing import Any, Dict

from foms.core.auth import log_access
from foms.core.cache import (
    DASHBOARD_FAMILY_DRAWING,
    DASHBOARD_FAMILY_SHIPMENT,
    invalidate_all_dashboard_slice_caches,
    invalidate_dashboard_families,
)
from foms.services import shipment_as_recommendation_cache
from foms.services.datetime_kst import now_utc_naive
from foms.services.orders.as_drawing import (
    current_round as current_drawing_round,
    open_as_cycle_id,
    open_round as open_drawing_round,
)
from foms.services.orders.order_action_audit import build_order_action_audit
from models import Order

logger = logging.getLogger("foms.api.cs.as_orders")


def invalidate_shipment_asrec_caches(
    reason: str, *, record_only: bool = False, shipment: bool = False
) -> None:
    """Dashboard + shipment AS recommendation cache bust (commit-after, best-effort).

    * 전이(접수·일정·일정 취소·시작·완료·재개봉, ``record_only=False``) — Tier A(broad):
      order.status 투영(AS↔CS↔AS_RECEIVED)과 AS 방문일이 바뀌어 출고 패널(AS 상태+방문일
      소속)·이력 단계 필터·시공 탭 사이 이동이 일어나므로 전체 무효화를 유지한다.
    * 기록(분류·비용·타임라인·판정·기준일정 링크·전달 링크, ``record_only=True``) —
      대시보드 캐시를 손으로 비우지 않는다. 모두 ``run_sd_mutation`` 이나 ``cycle_run.run_as_command`` 을 거쳐
      ``execute_order_mutation`` 으로 저장하므로 저장을 지켜보는 리스너가 커밋 직후 orders + 현재 단계
      family 를 비운다. 바뀌는 값(as_log·as_billing·cycle 분류·링크)은 7 family 캐시 DTO
      어디에도 없다. ``shipment=True``(분류·전달)는 ``shipment.*`` 투영을 바꾸므로 출고
      family 를 더 비운다(field_update 의 sales_delivery 선례).
    * AS 추천 캐시(별도 캐시)는 두 경우 모두 비운다.
    """
    try:
        if not record_only:
            invalidate_all_dashboard_slice_caches()
        elif shipment:
            invalidate_dashboard_families(DASHBOARD_FAMILY_SHIPMENT)
    except Exception:
        logger.warning("[AS-REC] dashboard cache invalidate failed (%s)", reason, exc_info=True)
    try:
        shipment_as_recommendation_cache.invalidate_shipment_as_recommendation_cache(reason=reason)
    except Exception:
        logger.warning("[AS-REC] shipment asrec cache invalidate failed (%s)", reason, exc_info=True)


def open_drawing_round_on_register(
    sd: Dict[str, Any], spec: Dict[str, Any], user: Any, *, as_stage: bool,
) -> str:
    """접수 mutation 안에서 AS 도면 차수를 연다.

    Returns:
        ``opened`` · ``already_open``(이미 그리는 중) · ``not_as_stage``(시공이 안 끝난 주문).
    """
    if not as_stage:
        return "not_as_stage"
    if current_drawing_round(sd) is not None:
        return "already_open"
    open_drawing_round(
        sd, source=spec["source"], status=spec["status"], memo=spec.get("memo") or "",
        actor_id=getattr(user, "id", None), actor_name=getattr(user, "name", "") or "",
        now_iso=now_utc_naive().isoformat(), cycle_id=open_as_cycle_id(sd),
        registered_as=bool(spec.get("registered_as")),
    )
    return "opened"


def invalidate_drawing_dashboards() -> None:
    """도면 작업실 목록 캐시를 비운다(실패는 TTL 이 결국 맞춘다)."""
    try:
        invalidate_dashboard_families(DASHBOARD_FAMILY_DRAWING)
    except Exception as err:  # noqa: BLE001 — 목록 캐시를 못 비워도 이미 끝난 저장은 그대로 둔다
        logger.warning("AS drawing dashboard invalidate failed: %s", err, exc_info=True)


def audit_as(
    order: Order,
    action: str,
    user_id: Any,
    note: str | None = None,
    extra: Dict[str, Any] | None = None,
) -> None:
    """AS 행위 1건을 구조화 감사로 남긴다(내용은 :func:`build_order_action_audit`)."""
    message, actor, fields = build_order_action_audit(order, action, user_id, note=note, extra=extra)
    log_access(message, actor, **fields)
