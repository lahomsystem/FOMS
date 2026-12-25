"""한 곳에서 가까운 일정을 거리 차례로 고른다."""

from __future__ import annotations

import datetime
from queue import SimpleQueue
from typing import Any, Callable

from sqlalchemy.orm import Session, load_only

from foms.areas.ship_recommend.service.nearby_items import (
    _LOGGER,
    GEOCODE_WORKERS,
    NEARBY_MAX_RESULTS,
    SEARCH_RADII_KM,
    haversine_km,
)
from foms.core.threads import ThreadPoolExecutor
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


def _candidate_coordinates(
    item: dict, converter: FOMSAddressConverter
) -> tuple[dict, float | None, float | None]:
    """후보 하나의 좌표. 주문에 저장된 좌표가 없으면 주소로 찾고, 못 찾으면 앞에 '경기' 를 붙여 한 번 더 찾는다."""
    if item.get("_db_lat") and item.get("_db_lng"):
        return item, item["_db_lat"], item["_db_lng"]

    address = item["address"]
    lat, lng, _, _ = converter.analyze_address(address)
    if not lat and not address.startswith(_geocode_region_prefixes()):
        lat, lng, _, _ = converter.analyze_address(f"경기 {address}")
    return item, lat, lng


def _geocode_candidates(
    valid_items: list[dict], converter: FOMSAddressConverter, warn: Callable[..., None]
) -> list[tuple[dict, float | None, float | None]]:
    """후보들의 좌표를 한꺼번에 찾아 먼저 끝난 것부터 담는다. 찾다가 실패한 후보는 좌표 없이 남긴다.

    거리가 같은 후보는 여기 담긴 차례대로 추천되므로 넣은 차례로 바꾸면 안 된다.
    """
    results: list[tuple[dict, float | None, float | None]] = []
    finished: SimpleQueue = SimpleQueue()
    with ThreadPoolExecutor(max_workers=min(GEOCODE_WORKERS, len(valid_items) or 1)) as executor:
        item_of = {}
        for item in valid_items:
            future = executor.submit(_candidate_coordinates, item, converter)
            item_of[future] = item
            future.add_done_callback(finished.put)
        for _ in item_of:
            future = finished.get()
            try:
                results.append(future.result())
            except Exception as geo_error:  # noqa: BLE001 — 주소 하나를 못 찾아도 나머지 후보는 추천해야 한다
                warn("[NEARBY] 좌표 변환 실패: %s", geo_error)
                results.append((item_of[future], None, None))
    return results


def _within_reach(
    geo_results: list[tuple[dict, float | None, float | None]], start_lat: float, start_lng: float
) -> list[dict]:
    """직선거리를 적고 가장 넓은 반경 안의 후보만 남긴다. 반경 안에 하나도 없으면 좌표를 찾은 후보를 모두 준다."""
    with_distance = []
    for item, lat, lng in geo_results:
        if lat and lng:
            item["_dist_km"] = haversine_km(start_lat, start_lng, lat, lng)
            item["_lat"] = lat
            item["_lng"] = lng
            with_distance.append(item)
    within_max = [item for item in with_distance if item["_dist_km"] <= SEARCH_RADII_KM[-1]]
    return within_max or with_distance


def _nearest_of_each_date(pool: list[dict]) -> list[dict]:
    """날짜마다 가장 가까운 후보 하나씩, 이른 날짜부터."""
    seen_dates: set[str] = set()
    result = []
    for item in sorted(pool, key=lambda item: (item.get("date") or "9999-99-99", item["_dist_km"])):
        date_key = item.get("date") or ""
        if date_key and date_key not in seen_dates:
            seen_dates.add(date_key)
            result.append(item)
    return result


def _days_until(item: dict, ref_day: datetime.date) -> int | None:
    """기준일부터 후보 날짜까지 남은 날. 지난 날짜는 0, 날짜를 읽을 수 없으면 None."""
    try:
        return max(0, (datetime.date.fromisoformat(item["date"]) - ref_day).days)
    except (ValueError, TypeError, KeyError):
        return None


def _near_and_soon(pool: list[dict], ref_date: str) -> list[dict]:
    """거리와 남은 날을 반씩 셈해 가깝고 이른 후보부터 세운다."""
    if not pool:
        return []
    try:
        ref_day = datetime.date.fromisoformat(ref_date)
    except (TypeError, ValueError):
        ref_day = get_today_kst()
    max_dist = max(item["_dist_km"] for item in pool) or 1.0
    days = [_days_until(item, ref_day) for item in pool]
    max_days = max((value for value in days if value is not None), default=1.0)

    def score(row: tuple[dict, int | None]) -> float:
        item, value = row
        day_part = (value / max_days) if (value is not None and max_days > 0) else 1.0
        return 0.5 * (item["_dist_km"] / max_dist) + 0.5 * day_part

    return [item for item, _ in sorted(zip(pool, days), key=score)]


def _fill_route(
    item: dict, converter: FOMSAddressConverter, start: tuple[float, float], timeout_sec: float | None
) -> None:
    """후보에 실제 길 거리와 시간을 적고, 셈할 때만 쓰던 칸을 답의 칸으로 바꾼다."""
    route_info = converter.calculate_route(*start, item["_lat"], item["_lng"], timeout=timeout_sec)
    if route_info.get("status") == "success":
        item["distance_km"] = route_info["distance_km"]
        item["duration_min"] = route_info["duration_min"]
        item["score_text"] = f"{route_info['distance_km']}km ({route_info['duration_min']}분)"
    else:
        item["score_text"] = f"약 {item['_dist_km']:.1f}km"
    item["dist_km"] = round(item["_dist_km"], 2)
    item.pop("_dist_km", None)
    item["lat"] = item.pop("_lat", None)
    item["lng"] = item.pop("_lng", None)


def _fill_routes(
    items: list[dict],
    converter: FOMSAddressConverter,
    start: tuple[float, float],
    timeout_sec: float | None,
    warn: Callable[..., None],
) -> None:
    """고른 후보들의 길을 한꺼번에 찾는다. 여러 목록에 든 후보도 길은 한 번만 찾는다."""
    once: dict[int, dict] = {}
    for item in items:
        once.setdefault(item["id"], item)
    with ThreadPoolExecutor(max_workers=min(len(once) or 1, 15)) as executor:
        futures = [executor.submit(_fill_route, item, converter, start, timeout_sec) for item in once.values()]
        for future in futures:
            try:
                future.result()
            except Exception as route_error:  # noqa: BLE001 — 길 하나를 못 찾아도 나머지 후보는 답해야 한다
                warn("[NEARBY] 경로 계산 실패: %s", route_error)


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
    """후보의 좌표를 찾아 가까운 차례 · 날짜 차례 · 둘을 섞은 차례로 고르고 길 거리를 붙인다.

    시공 후보와 실측 후보가 같은 셈을 쓴다. ``compute_construction_nearby_success_payload`` 는
    이 함수의 다른 이름이다.
    """
    warn = log_warning or _LOGGER.warning
    pool = _within_reach(_geocode_candidates(valid_items, converter, warn), start_lat, start_lng)
    chosen = {
        "by_distance": sorted(pool, key=lambda item: (item["_dist_km"], item.get("date") or "9999-99-99")),
        "by_date": _nearest_of_each_date(pool),
        "by_combined": _near_and_soon(pool, ref_date),
    }
    chosen = {name: items[:NEARBY_MAX_RESULTS] for name, items in chosen.items()}
    _fill_routes(
        [item for items in chosen.values() for item in items],
        converter, (start_lat, start_lng), route_timeout_sec, warn,
    )
    return {
        "success": True,
        **{name: [item for item in items if "dist_km" in item] for name, items in chosen.items()},
        "search_radius_km": SEARCH_RADII_KM[-1],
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
