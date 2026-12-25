"""한 곳에서 가까운 일정을 거리 차례로 고른다."""

from __future__ import annotations

import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Callable

from sqlalchemy.orm import Session, load_only

from foms.areas.ship_recommend.service.nearby_items import (
    _LOGGER,
    GEOCODE_WORKERS,
    NEARBY_MAX_RESULTS,
    SEARCH_RADII_KM,
    haversine_km,
)
from foms.services.common.address_converter import FOMSAddressConverter
from foms.services.datetime_kst import get_today_kst
from models import Order


def resolve_nearby_start_coordinates(
    db: Session,
    converter: FOMSAddressConverter,
    target_address: str,
    request_lat: float | None,
    request_lng: float | None,
    exclude_id: int | None,
) -> tuple[float, float]:
    """Resolve start lat/lng for nearby search; raises ValueError if impossible."""
    if not (request_lat and request_lng) and exclude_id:
        source_order = (
            db.query(Order)
            .options(load_only(Order.id, Order.lat, Order.lng, Order.geocode_status))
            .filter(Order.id == exclude_id)
            .first()
        )
        if source_order and source_order.lat and source_order.lng:
            request_lat = float(source_order.lat)
            request_lng = float(source_order.lng)

    if request_lat and request_lng:
        return request_lat, request_lng

    start_lat, start_lng, _, _ = converter.analyze_address(target_address)
    if not start_lat or not start_lng:
        raise ValueError("기준 주소 좌표 변환 실패")
    return start_lat, start_lng


def _geocode_region_prefixes() -> tuple[str, ...]:
    return (
        "서울",
        "경기",
        "인천",
        "부산",
        "대구",
        "광주",
        "대전",
        "울산",
        "세종",
        "강원",
        "충북",
        "충남",
        "전북",
        "전남",
        "경북",
        "경남",
        "제주",
    )


def compute_nearby_success_payload(
    *,
    valid_items: list[dict],
    converter: FOMSAddressConverter,
    start_lat: float,
    start_lng: float,
    ref_date: str,
    log_warning: Callable[..., None] | None = None,
    route_timeout_sec: float | None = None,
) -> dict[str, Any]:
    """Geocode, rank, and route-score nearby candidates (legacy nearby contract).

    후보 종류(시공/실측)에 무관한 공통 계산부다. 기존 이름
    ``compute_construction_nearby_success_payload`` 는 이 함수의 별칭으로 남는다.
    """
    warn = log_warning or _LOGGER.warning

    def geocode_item(item: dict):
        if item.get("_db_lat") and item.get("_db_lng"):
            return item, item["_db_lat"], item["_db_lng"]

        address = item["address"]
        lat, lng, _, _ = converter.analyze_address(address)
        has_region_prefix = address.startswith(_geocode_region_prefixes())
        if not lat and not has_region_prefix:
            lat, lng, _, _ = converter.analyze_address(f"경기 {address}")
        return item, lat, lng

    geo_results: list[tuple[dict, float | None, float | None]] = []
    with ThreadPoolExecutor(
        max_workers=min(GEOCODE_WORKERS, len(valid_items) or 1)
    ) as executor:
        futures = {executor.submit(geocode_item, item): item for item in valid_items}
        for future in as_completed(futures):
            try:
                geo_results.append(future.result())
            except Exception as geo_error:
                warn("[NEARBY] 좌표 변환 실패: %s", geo_error)
                geo_results.append((futures[future], None, None))

    with_distance = []
    for item, lat, lng in geo_results:
        if lat and lng:
            item["_dist_km"] = haversine_km(start_lat, start_lng, lat, lng)
            item["_lat"] = lat
            item["_lng"] = lng
            with_distance.append(item)

    max_radius = SEARCH_RADII_KM[-1]
    within_max = [item for item in with_distance if item["_dist_km"] <= max_radius]
    pool = within_max if within_max else with_distance
    used_radius = max_radius

    by_distance = sorted(
        pool, key=lambda item: (item["_dist_km"], item.get("date") or "9999-99-99")
    )[:NEARBY_MAX_RESULTS]

    def _dedup_by_date(items: list[dict]) -> list[dict]:
        by_date_dist = sorted(
            items,
            key=lambda item: (item.get("date") or "9999-99-99", item["_dist_km"]),
        )
        seen_dates: set[str] = set()
        result = []
        for item in by_date_dist:
            date_key = item.get("date") or ""
            if date_key and date_key not in seen_dates:
                seen_dates.add(date_key)
                result.append(item)
        return result

    by_date = _dedup_by_date(pool)[:NEARBY_MAX_RESULTS]

    try:
        ref_obj = datetime.date.fromisoformat(ref_date)
    except Exception:
        ref_obj = get_today_kst()

    if pool:
        max_dist = max(item["_dist_km"] for item in pool) or 1.0

        def _safe_days(item: dict) -> float | None:
            try:
                return max(
                    0,
                    (datetime.date.fromisoformat(item["date"]) - ref_obj).days,
                )
            except (ValueError, TypeError, KeyError):
                return None

        day_values_raw = [_safe_days(item) for item in pool]
        valid_days = [value for value in day_values_raw if value is not None]
        max_days = max(valid_days) if valid_days else 1.0

        def _norm_days(value) -> float:
            return (value / max_days) if (value is not None and max_days > 0) else 1.0

        scored = sorted(
            zip(pool, day_values_raw),
            key=lambda row: 0.5 * (row[0]["_dist_km"] / max_dist)
            + 0.5 * _norm_days(row[1]),
        )
        by_combined = [item for item, _ in scored[:NEARBY_MAX_RESULTS]]
    else:
        by_distance = []
        by_date = []
        by_combined = []

    def route_item(item: dict):
        route_info = converter.calculate_route(
            start_lat, start_lng, item["_lat"], item["_lng"], timeout=route_timeout_sec
        )
        if route_info.get("status") == "success":
            item["distance_km"] = route_info["distance_km"]
            item["duration_min"] = route_info["duration_min"]
            item["score_text"] = (
                f"{route_info['distance_km']}km ({route_info['duration_min']}분)"
            )
        else:
            item["score_text"] = f"약 {item['_dist_km']:.1f}km"
        item["dist_km"] = round(item["_dist_km"], 2)
        item.pop("_dist_km", None)
        item["lat"] = item.pop("_lat", None)
        item["lng"] = item.pop("_lng", None)
        return item

    seen_route_ids: set[int] = set()
    route_targets: list[dict] = []
    for item in by_distance + by_date + by_combined:
        if item["id"] not in seen_route_ids:
            seen_route_ids.add(item["id"])
            route_targets.append(item)

    with ThreadPoolExecutor(max_workers=min(len(route_targets) or 1, 15)) as executor:
        futures = [executor.submit(route_item, item) for item in route_targets]
        for future in as_completed(futures):
            try:
                future.result()
            except Exception as route_error:
                warn("[NEARBY] 경로 계산 실패: %s", route_error)

    def _routed(items: list[dict]) -> list[dict]:
        return [item for item in items if "dist_km" in item]

    return {
        "success": True,
        "by_distance": _routed(by_distance),
        "by_date": _routed(by_date),
        "by_combined": _routed(by_combined),
        "search_radius_km": used_radius,
        "ref_lat": start_lat,
        "ref_lng": start_lng,
    }


#: 기존 호출자·테스트가 쓰는 이름. 동작·시그니처는 위 함수와 동일하다.
compute_construction_nearby_success_payload = compute_nearby_success_payload


def compute_construction_nearby_fallback_payload(
    valid_items: list[dict], target_address: str
) -> dict[str, Any]:
    """Token-similarity fallback when Kakao path fails (legacy nearby contract)."""
    target_tokens = set(target_address.split())
    for item in valid_items:
        order_tokens = set(item["address"].split())
        item["_score"] = len(target_tokens & order_tokens)
        item["score_text"] = ""

    valid_items.sort(key=lambda item: (-item.get("_score", 0), item.get("date") or "9999-99-99"))
    fallback_results = valid_items[:NEARBY_MAX_RESULTS]
    for item in fallback_results:
        item.pop("_score", None)

    return {
        "success": True,
        "by_distance": fallback_results,
        "by_date": sorted(
            fallback_results, key=lambda item: item.get("date") or "9999-99-99"
        ),
        "by_combined": fallback_results,
        "search_radius_km": None,
    }
