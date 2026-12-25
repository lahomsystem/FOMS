"""추천을 받을 출고 줄을 만들고 추천을 셈한다."""

from __future__ import annotations

import logging
from copy import deepcopy
from typing import Any

from foms.areas.ship_assign.service.separate_install import judge_order, separate_map
from foms.areas.ship_recommend.queries.orders import _load_orders_map
from foms.areas.ship_recommend.service.linked import (
    _build_linked_schedules_for_targets,
    _enrich_recommendations,
)
from foms.areas.ship_recommend.service.nearby_items import (
    get_order_display_customer_name,
)
from foms.areas.ship_recommend.service.nearby_targets import (
    recommend_nearby_schedules_for_targets,
)
from foms.services.common.address_converter import FOMSAddressConverter
from foms.services.common.ept_b7_profile import phase
from foms.services.erp_shipment_settings import load_erp_shipment_settings
from foms.services.geocode_helpers import get_order_display_address
from foms.services.shipment_as_recommendation_cache import (
    build_target_cache_key,
    get_cached_target,
    get_or_compute_candidate_pool,
    make_route_provider,
    release_target_lock,
    set_cached_target,
    try_acquire_target_lock,
)
from models import Order

logger = logging.getLogger(__name__)
SHREC_SOURCE = "shipment_dashboard_as_recommendation"
AS_STATUSES = ("AS", "AS_RECEIVED")
SHIPMENT_AS_ROW_STATUSES = ("AS", "AS_RECEIVED", "AS_COMPLETED")
RULE_VERSION = "shipment_asrec_target_v3:duration30:limit2:route10:unscheduled-only:map-coords"


def _build_targets_for_order_ids(db, order_ids: list[int]) -> list[dict[str, Any]]:
    """Build shipment target rows for recommendation (same shape as legacy API).

    별도 시공 줄(우리 시공팀이 그 집에 안 간다)은 기준에서 뺀다 — 사장님 2026-12-03 답 "별도 줄은 기준에서 빼기"
    (설계서 2026-12-03-separate-install-count §12-15). 같이 든 주문(우리 + 별도 이름)은 우리 줄이라 그대로 기준이다.
    """
    shipment_orders = _load_orders_map(db, order_ids)
    sep_map = separate_map(load_erp_shipment_settings()) if shipment_orders else {}
    targets_in: list[dict[str, Any]] = []
    for oid in order_ids:
        order = shipment_orders.get(oid)
        if not order or not _is_valid_shipment_target(order):
            continue
        cdate = _shipment_construction_date(order)
        if _is_separate_line(order, cdate, sep_map):
            continue
        workers = _shipment_workers(order)
        row: dict[str, Any] = {
            "order_id": oid,
            "customer_name": get_order_display_customer_name(order),
            "address": get_order_display_address(order),
            "target_date": cdate,
            "workers": workers,
        }
        if order.lat and order.lng and order.geocode_status == "success":
            row["cached_lat"] = float(order.lat)
            row["cached_lng"] = float(order.lng)
        targets_in.append(row)
    return targets_in


def _release_db_connection(db) -> None:
    """외부 호출(카카오) 직전에 이 요청의 DB 트랜잭션을 끝내 연결을 풀에 돌려준다.

    추천·예열은 읽기만 하므로 끝낼 방법은 rollback 이다(요청 끝 ``close_db`` 도 commit 없이
    닫는다). 예전에는 카카오 응답을 기다리는 수 초 동안 연결을 쥐고 있었다 — 운영 예열 p50 7.9초,
    한 인스턴스에서 최대 7개 동시(프로세스당 풀 5+5). 이후 DB 를 다시 쓰면(모달 응답의 연결 목록·
    타임라인) 세션이 새 연결을 자동으로 빌린다. 미리 읽어 둔 값은 전부 dict 라 만료 영향이 없다.
    """
    try:
        db.rollback()
    except Exception:  # noqa: BLE001 - 반납 실패는 예전 동작(쥔 채 진행)과 같다
        logger.warning("[AS-REC] DB 연결 반납 실패(계속 진행)", exc_info=True)


def _compute_recommendation_payload(
    *,
    db,
    order_ids: list[int],
    selected_date: str | None,
    return_targets: bool,
    singleflight: bool = False,
) -> dict[str, Any]:
    """
    Shared core for GET-like recommendation + prewarm.
    Candidate pool cache + per-target cache + route_provider injection.

    ``singleflight`` (예열 전용): 같은 타깃을 다른 요청이 계산 중이면 건너뛴다.
    ``return_targets`` 가 False(예열)면 화면용 조립(연결 목록·타임라인)을 하지 않는다 —
    결과를 버리기 때문이다.
    """
    converter = FOMSAddressConverter()
    with phase("asrec_pool"):
        pool, pool_stats = get_or_compute_candidate_pool(
            db,
            converter,
            source_value=SHREC_SOURCE,
            as_statuses=AS_STATUSES,
            log_warning=logger.warning,
        )
    link_as_to_shipment = {}
    raw_link = pool.get("link_as_to_shipment") or {}
    for k, v in raw_link.items():
        try:
            link_as_to_shipment[int(k)] = int(v)
        except (TypeError, ValueError):
            continue

    candidates_in = pool.get("candidates") or []
    pool_version = str(pool.get("pool_version") or "")

    with phase("asrec_targets"):
        targets_in = _build_targets_for_order_ids(db, order_ids)
    cache_meta: dict[str, Any] = {
        "candidate_pool_hit": bool(pool_stats.get("candidate_pool_hit")),
        "candidate_count": int(pool_stats.get("candidate_count") or 0),
        "target_hits": 0,
        "target_misses": 0,
        "route_hits": 0,
        "route_misses": 0,
        "target_inflight_skips": 0,
        "prewarmed": False,
    }

    route_stats: dict[str, Any] = {"route_hits": 0, "route_misses": 0}
    route_provider = make_route_provider(converter, route_stats, log_warning=logger.warning)

    hits: dict[int, dict[str, Any]] = {}
    miss_list: list[dict[str, Any]] = []
    for tgt in targets_in:
        oid = int(tgt["order_id"])
        ck = build_target_cache_key(tgt, pool_version, RULE_VERSION)
        cached = get_cached_target(ck)
        if cached:
            hits[oid] = deepcopy(cached)
            cache_meta["target_hits"] += 1
        else:
            miss_list.append(tgt)
            cache_meta["target_misses"] += 1

    held_locks: list[tuple[str, str]] = []
    if singleflight and miss_list:
        mine: list[dict[str, Any]] = []
        for tgt in miss_list:
            lock_ck = build_target_cache_key(tgt, pool_version, RULE_VERSION)
            acquired, token = try_acquire_target_lock(lock_ck)
            if acquired:
                mine.append(tgt)
                held_locks.append((lock_ck, token))
            else:
                cache_meta["target_inflight_skips"] += 1
        miss_list = mine

    merged_miss: dict[int, dict[str, Any]] = {}
    partial_all = False
    warnings_all: list[str] = []

    try:
        if miss_list:
            # 여기부터 카카오(지오코딩·길찾기)를 부른다. 필요한 DB 값은 위에서 dict 로 다 읽었다.
            _release_db_connection(db)
            with phase("asrec_recommend"):
                chunk_size = 5
                for i in range(0, len(miss_list), chunk_size):
                    chunk = miss_list[i : i + chunk_size]
                    batch = recommend_nearby_schedules_for_targets(
                        converter=converter,
                        targets=chunk,
                        candidates=candidates_in,
                        route_provider=route_provider,
                        reference_date=selected_date,
                        include_workers=True,
                        log_warning=logger.warning,
                    )
                    partial_all = partial_all or bool(batch.get("partial"))
                    warnings_all.extend(list(batch.get("warnings") or []))
                    for src_tgt, tgt_row in zip(chunk, batch.get("targets") or []):
                        oid = int(tgt_row["order_id"])
                        merged_miss[oid] = tgt_row
                        ck = build_target_cache_key(src_tgt, pool_version, RULE_VERSION)
                        to_store = deepcopy(tgt_row)
                        to_store.pop("linked_as_schedules", None)
                        set_cached_target(ck, to_store)
    finally:
        for lock_ck, lock_token in held_locks:
            release_target_lock(lock_ck, lock_token)

    cache_meta["route_hits"] = int(route_stats.get("route_hits") or 0)
    cache_meta["route_misses"] = int(route_stats.get("route_misses") or 0)

    final_targets: list[dict[str, Any]] = []
    for tgt in targets_in:
        oid = int(tgt["order_id"])
        row = hits.get(oid) or merged_miss.get(oid)
        if row is None:
            final_targets.append(
                {
                    "order_id": oid,
                    "customer_name": tgt.get("customer_name") or "",
                    "address": (tgt.get("address") or "").strip(),
                    "target_date": tgt.get("target_date") or "",
                    "workers": list(tgt.get("workers") or []),
                    "recommendations": [],
                    "linked_as_schedules": [],
                    "message": "추천 결과를 만들 수 없습니다.",
                }
            )
            continue
        final_targets.append(deepcopy(row))

    for tgt in final_targets:
        tgt.pop("linked_as_schedules", None)

    if not return_targets:
        # 예열: 캐시만 채우고 결과는 버린다. 연결 목록·타임라인 조립(DB 재조회)은 할 이유가 없다.
        return {
            "targets": [],
            "targets_len": len(final_targets),
            "partial": partial_all,
            "warnings": warnings_all,
            "cache": cache_meta,
        }

    with phase("asrec_enrich"):
        _enrich_recommendations(
            final_targets, link_as_to_shipment, db=db, render_timeline=return_targets
        )
    with phase("asrec_linked"):
        linked_by = _build_linked_schedules_for_targets(db, order_ids, link_as_to_shipment)
    for tgt in final_targets:
        tgt["linked_as_schedules"] = linked_by.get(int(tgt["order_id"]), [])

    return {
        "targets": final_targets,
        "targets_len": len(final_targets),
        "partial": partial_all,
        "warnings": warnings_all,
        "cache": cache_meta,
    }


def _shipment_construction_date(order: Order) -> str:
    sd = getattr(order, "structured_data", None) or {}
    if order.is_erp_order and isinstance(sd, dict):
        cons = (sd.get("schedule") or {}).get("construction") or {}
        d = (cons.get("date") or "").strip()
        if d:
            return str(d)
    if getattr(order, "scheduled_date", None):
        return str(order.scheduled_date)
    return ""


def _shipment_workers(order: Order) -> list[str]:
    sd = getattr(order, "structured_data", None) or {}
    if not isinstance(sd, dict):
        return []
    workers = (sd.get("shipment") or {}).get("construction_workers") or []
    if not isinstance(workers, list):
        return []
    return [str(w).strip() for w in workers if str(w).strip()]


def _is_valid_shipment_target(order: Order) -> bool:
    if order.status == "DELETED" or order.deleted_at is not None:
        return False
    if order.status in SHIPMENT_AS_ROW_STATUSES:
        return False
    return True


def _is_separate_line(order: Order, cdate: str, sep_map: dict[str, str]) -> bool:
    """기준 출고 주문의 그 시공일 줄이 별도 시공인가(출고 화면 '별도 시공' 묶음과 같은 판정 — 쿼리 0).

    날은 추천이 기준으로 쓰는 시공일(``target_date`` — [넣기]가 AS 방문일로 쓰는 날)이다. 지방 상차(지방 주문 + 상차 예정일)는
    별도 상자가 비어도 저절로 별도다.

    Args:
        order: 기준 출고 주문(``_load_orders_map`` 이 판정 칸까지 읽어 둔 것).
        cdate: ``_shipment_construction_date`` 결과(없으면 빈 글 — 이름으로만 가른다).
        sep_map: 별도 시공 상자 지도(``separate_install.separate_map``).

    Returns:
        별도 시공 줄이면 True.
    """
    return judge_order(order, cdate or None, sep_map).separate
