"""추천을 받을 출고 줄을 만들고 추천을 셈한다."""

from __future__ import annotations

import logging
from copy import deepcopy
from typing import Any, Callable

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
from foms.core.address import FOMSAddressConverter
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

logger = logging.getLogger("foms.api.shipment.recommendations")
SHREC_SOURCE = "shipment_dashboard_as_recommendation"
AS_STATUSES = ("AS", "AS_RECEIVED")
SHIPMENT_AS_ROW_STATUSES = ("AS", "AS_RECEIVED", "AS_COMPLETED")
RULE_VERSION = "shipment_asrec_target_v3:duration30:limit2:route10:unscheduled-only:map-coords"


def _build_targets_for_order_ids(db, order_ids: list[int]) -> list[dict[str, Any]]:
    """Build shipment target rows for recommendation (same shape as legacy API).

    별도 시공 줄(우리 시공팀이 그 집에 안 간다)은 기준에서 뺀다. 같이 든 주문(우리 + 별도 이름)은 우리 줄이라 그대로 기준이다.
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
    except Exception:  # noqa: BLE001 — 반납하지 못해도 연결을 쥔 채 추천을 이어 간다
        logger.warning("[AS-REC] DB 연결 반납 실패(계속 진행)", exc_info=True)


def _linked_shipment_of(pool: dict[str, Any]) -> dict[int, int]:
    """AS 주문 번호로 그 AS 가 붙어 있는 출고 주문 번호를 찾는 표. 숫자가 아닌 줄은 뺀다."""
    linked = {}
    for as_id, shipment_id in (pool.get("link_as_to_shipment") or {}).items():
        try:
            linked[int(as_id)] = int(shipment_id)
        except (TypeError, ValueError):
            continue
    return linked


def _split_cached(
    targets: list[dict[str, Any]], pool_version: str
) -> tuple[dict[int, dict[str, Any]], list[dict[str, Any]]]:
    """전에 셈해 둔 추천을 꺼낸다. 두 번째 값은 새로 셈해야 하는 출고 줄이다."""
    rows: dict[int, dict[str, Any]] = {}
    misses: list[dict[str, Any]] = []
    for target in targets:
        cached = get_cached_target(build_target_cache_key(target, pool_version, RULE_VERSION))
        if cached:
            rows[int(target["order_id"])] = deepcopy(cached)
        else:
            misses.append(target)
    return rows, misses


def _lock_targets(
    targets: list[dict[str, Any]], pool_version: str
) -> tuple[list[dict[str, Any]], list[tuple[str, str]]]:
    """다른 요청이 셈하고 있지 않은 출고 줄만 잠근다. 두 번째 값은 나중에 풀 잠금이다."""
    mine: list[dict[str, Any]] = []
    locks: list[tuple[str, str]] = []
    for target in targets:
        key = build_target_cache_key(target, pool_version, RULE_VERSION)
        acquired, token = try_acquire_target_lock(key)
        if acquired:
            mine.append(target)
            locks.append((key, token))
    return mine, locks


def _recommend_and_store(
    targets: list[dict[str, Any]], pool_version: str, **options: Any
) -> tuple[dict[int, dict[str, Any]], bool, list[str]]:
    """출고 줄을 다섯씩 묶어 추천을 셈하고 저장해 둔다. ``options`` 는 추천 함수에 그대로 넘긴다."""
    rows: dict[int, dict[str, Any]] = {}
    partial = False
    warnings: list[str] = []
    chunk_size = 5
    for start in range(0, len(targets), chunk_size):
        chunk = targets[start : start + chunk_size]
        batch = recommend_nearby_schedules_for_targets(
            targets=chunk, include_workers=True, log_warning=logger.warning, **options
        )
        partial = partial or bool(batch.get("partial"))
        warnings.extend(batch.get("warnings") or [])
        for target, row in zip(chunk, batch.get("targets") or []):
            rows[int(row["order_id"])] = row
            to_store = deepcopy(row)
            to_store.pop("linked_as_schedules", None)
            set_cached_target(build_target_cache_key(target, pool_version, RULE_VERSION), to_store)
    return rows, partial, warnings


def _recommend_misses(
    db, misses: list[dict[str, Any]], pool_version: str, *, singleflight: bool, **options: Any
) -> tuple[dict[int, dict[str, Any]], bool, list[str], int]:
    """저장된 추천이 없는 출고 줄을 셈한다. 마지막 값은 다른 요청이 셈하고 있어 건너뛴 줄 수다."""
    mine, locks = _lock_targets(misses, pool_version) if singleflight else (misses, [])
    skipped = len(misses) - len(mine)
    try:
        if not mine:
            return {}, False, [], skipped
        # 카카오를 부르기 전에 DB 연결을 돌려준다. 필요한 값은 부른 쪽이 다 읽었다.
        _release_db_connection(db)
        with phase("asrec_recommend"):
            return (*_recommend_and_store(mine, pool_version, **options), skipped)
    finally:
        for key, token in locks:
            release_target_lock(key, token)


def _answer_row(target: dict[str, Any], row: dict[str, Any] | None) -> dict[str, Any]:
    """출고 줄 하나의 답. 셈한 추천이 없으면 만들지 못했다는 글을 담는다."""
    if row is not None:
        answer = deepcopy(row)
        answer.pop("linked_as_schedules", None)
        return answer
    return {
        "order_id": int(target["order_id"]),
        "customer_name": target.get("customer_name") or "",
        "address": (target.get("address") or "").strip(),
        "target_date": target.get("target_date") or "",
        "workers": list(target.get("workers") or []),
        "recommendations": [],
        "message": "추천 결과를 만들 수 없습니다.",
    }


def _cache_report(
    pool_stats: dict[str, Any], route_stats: dict[str, Any], targets: int, misses: int, skipped: int
) -> dict[str, Any]:
    """저장해 둔 것을 얼마나 다시 썼는지. 답과 로그에 함께 싣는다."""
    return {
        "candidate_pool_hit": bool(pool_stats.get("candidate_pool_hit")),
        "candidate_count": int(pool_stats.get("candidate_count") or 0),
        "target_hits": targets - misses,
        "target_misses": misses,
        "route_hits": int(route_stats.get("route_hits") or 0),
        "route_misses": int(route_stats.get("route_misses") or 0),
        "target_inflight_skips": skipped,
        "prewarmed": False,
    }


def _add_screen_parts(
    db, answers: list[dict[str, Any]], order_ids: list[int], linked: dict[int, int], render: Callable[..., str] | None
) -> None:
    """화면에 보일 연결 상태 · AS 이력 · 이미 붙은 AS 목록을 답에 채운다."""
    with phase("asrec_enrich"):
        _enrich_recommendations(answers, linked, db=db, render=render)
    with phase("asrec_linked"):
        linked_by = _build_linked_schedules_for_targets(db, order_ids, linked)
    for answer in answers:
        answer["linked_as_schedules"] = linked_by.get(int(answer["order_id"]), [])


def _compute_recommendation_payload(
    *,
    db,
    order_ids: list[int],
    selected_date: str | None,
    return_targets: bool,
    singleflight: bool = False,
    render: Callable[..., str] | None = None,
) -> dict[str, Any]:
    """추천 보기와 미리 셈이 함께 쓰는 셈.

    미리 셈은 ``singleflight`` 를 켜서 다른 요청이 셈하고 있는 출고 줄을 건너뛰고,
    ``return_targets`` 를 꺼서 화면에 보일 것을 만들지 않는다. ``render`` 는 AS 이력을 그리는 함수다.
    """
    converter = FOMSAddressConverter()
    with phase("asrec_pool"):
        pool, pool_stats = get_or_compute_candidate_pool(
            db, converter, source_value=SHREC_SOURCE, as_statuses=AS_STATUSES, log_warning=logger.warning
        )
    linked = _linked_shipment_of(pool)
    pool_version = str(pool.get("pool_version") or "")
    with phase("asrec_targets"):
        targets = _build_targets_for_order_ids(db, order_ids)

    route_stats: dict[str, Any] = {"route_hits": 0, "route_misses": 0}
    route_provider = make_route_provider(converter, route_stats, log_warning=logger.warning)
    rows, misses = _split_cached(targets, pool_version)
    fresh, partial, warnings, skipped = _recommend_misses(
        db, misses, pool_version, singleflight=singleflight,
        converter=converter, candidates=pool.get("candidates") or [],
        route_provider=route_provider, reference_date=selected_date,
    )
    rows.update(fresh)

    answers = [_answer_row(target, rows.get(int(target["order_id"]))) for target in targets]
    if return_targets:
        _add_screen_parts(db, answers, order_ids, linked, render)
    return {
        "targets": answers if return_targets else [],
        "targets_len": len(answers),
        "partial": partial,
        "warnings": warnings,
        "cache": _cache_report(pool_stats, route_stats, len(targets), len(misses), skipped),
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
