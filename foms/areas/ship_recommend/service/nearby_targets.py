"""출고 줄 여럿에 가까운 AS 를 한꺼번에 추천한다."""

from __future__ import annotations

from typing import Any, Callable, NamedTuple

from foms.areas.ship_recommend.service.nearby import _geocode_region_prefixes
from foms.areas.ship_recommend.service.nearby_items import (
    _LOGGER,
    GEOCODE_WORKERS,
    haversine_km,
)
from foms.core.threads import ThreadPoolExecutor
from foms.services.common.address_converter import FOMSAddressConverter
from foms.services.common.ept_b7_profile import phase


def _geocode_address_for_batch(
    address: str, converter: FOMSAddressConverter
) -> tuple[float | None, float | None]:
    """Resolve lat/lng for one address (경기 prefix retry matches nearby)."""
    if not (address or "").strip():
        return None, None
    lat, lng, _, _ = converter.analyze_address(address)
    if not lat and not address.startswith(_geocode_region_prefixes()):
        lat, lng, _, _ = converter.analyze_address(f"경기 {address}")
    return lat, lng


def _batch_geocode_unique_addresses(
    addresses: set[str],
    converter: FOMSAddressConverter,
    warn: Callable[..., None],
) -> dict[str, tuple[float | None, float | None]]:
    """Parallel geocode for unique non-empty addresses."""
    unique = sorted({a.strip() for a in addresses if (a or "").strip()})
    out: dict[str, tuple[float | None, float | None]] = {}

    def one(addr: str) -> None:
        try:
            out[addr] = _geocode_address_for_batch(addr, converter)
        except Exception as exc:  # noqa: BLE001 — 주소 하나를 못 찾아도 나머지 추천은 이어 간다
            warn("[AS-REC] geocode 실패 (%s): %s", addr, exc)
            out[addr] = (None, None)

    with ThreadPoolExecutor(max_workers=min(GEOCODE_WORKERS, len(unique) or 1)) as ex:
        futs = [ex.submit(one, a) for a in unique]
        for fut in futs:
            try:
                fut.result()
            except Exception as exc:  # noqa: BLE001 — 일 하나가 실패해도 나머지 추천은 이어 간다
                warn("[AS-REC] geocode 작업 오류: %s", exc)
    return out


def _cached_lat_lng(entity: dict[str, Any]) -> tuple[float, float] | None:
    """행에 실린 DB 좌표(``cached_lat``/``cached_lng``). 없거나 숫자가 아니면 None."""
    clat = entity.get("cached_lat")
    clng = entity.get("cached_lng")
    if clat is not None and clng is not None:
        try:
            return float(clat), float(clng)
        except (TypeError, ValueError):
            return None
    return None


def _entity_lat_lng(
    entity: dict[str, Any], geo_map: dict[str, tuple[float | None, float | None]]
) -> tuple[float | None, float | None]:
    """Prefer DB cache on entity, else geo_map by address."""
    cached = _cached_lat_lng(entity)
    if cached is not None:
        return cached
    addr = (entity.get("address") or "").strip()
    return geo_map.get(addr, (None, None))


def _addresses_needing_geocode(
    targets: list[dict[str, Any]], candidates: list[dict[str, Any]]
) -> set[str]:
    """지오코딩이 실제로 필요한 주소만 모은다.

    :func:`_entity_lat_lng` 는 DB 좌표가 있으면 ``geo_map`` 을 보지 않고, 방문일이 이미 잡힌
    후보는 순위·대체 추천 어디에도 들어가지 않는다. 그 둘을 빼도 결과는 같다. 예전에는 후보
    전원(최대 800건)의 주소를 매 요청 변환했다 — 프로세스 캐시가 비는 재배포 직후엔 그만큼
    카카오 호출이 났다(로컬 재현: 후보 120건, 빈 캐시에서 이 단계 4.2초 → 0.7초).
    """
    out: set[str] = set()
    for row in targets:
        addr = (row.get("address") or "").strip()
        if addr and _cached_lat_lng(row) is None:
            out.add(addr)
    for row in candidates:
        if (row.get("current_visit_date") or "").strip():
            continue
        addr = (row.get("address") or "").strip()
        if addr and _cached_lat_lng(row) is None:
            out.add(addr)
    return out


def _token_overlap_score(addr_a: str, addr_b: str) -> int:
    tokens_a = set((addr_a or "").split())
    tokens_b = set((addr_b or "").split())
    return len(tokens_a & tokens_b)


class _Ranked(NamedTuple):
    """출고지 하나에서 잰 후보 하나."""

    straight_km: float
    candidate: dict[str, Any]
    lat: float
    lng: float


class _RouteJob(NamedTuple):
    """길을 찾을 출고지와 후보 한 쌍."""

    target_index: int
    start: tuple[float, float]
    ranked: _Ranked


_GeoMap = dict[str, tuple[float | None, float | None]]
_Routes = dict[tuple[int, int], dict[str, Any]]


def _rank_by_straight_line(
    start: tuple[float | None, float | None], candidates: list[dict[str, Any]], geo_map: _GeoMap
) -> list[_Ranked]:
    """방문일이 아직 없고 좌표가 있는 후보를 직선거리가 가까운 차례로 세운다."""
    start_lat, start_lng = start
    if start_lat is None or start_lng is None:
        return []
    ranked = []
    for candidate in candidates:
        if (candidate.get("current_visit_date") or "").strip() or not (candidate.get("address") or "").strip():
            continue
        lat, lng = _entity_lat_lng(candidate, geo_map)
        if lat is not None and lng is not None:
            ranked.append(_Ranked(haversine_km(start_lat, start_lng, lat, lng), candidate, lat, lng))
    ranked.sort(key=lambda row: row.straight_km)
    return ranked


def _pick_route_jobs(
    starts: list[tuple[float | None, float | None]],
    ranked_by_target: list[list[_Ranked]],
    per_target: int,
    budget: int,
) -> tuple[list[_RouteJob], bool]:
    """길을 찾을 쌍을 가까운 차례로 고른다. 길 찾기 횟수가 모자라 다 못 고르면 두 번째 값이 True 다."""
    jobs: list[_RouteJob] = []
    partial = False
    for index, (start, ranked) in enumerate(zip(starts, ranked_by_target)):
        if None in start:
            continue
        wanted = ranked[:per_target]
        left = max(budget - len(jobs), 0)
        jobs.extend(_RouteJob(index, start, row) for row in wanted[:left])
        used_up = budget - len(jobs) <= 0
        if len(wanted) > left or (used_up and index < len(starts) - 1):
            partial = True
    return jobs, partial


def _find_routes(
    jobs: list[_RouteJob],
    provider: Callable[..., Any],
    timeout_sec: float,
    concurrency: int,
    warn: Callable[..., None],
) -> _Routes:
    """고른 쌍의 길을 한꺼번에 찾는다. 찾다가 실패한 쌍은 실패했다는 답으로 남긴다."""
    routes: _Routes = {}

    def find(job: _RouteJob) -> None:
        order_id = int(job.ranked.candidate["order_id"])
        try:
            info = provider(*job.start, job.ranked.lat, job.ranked.lng, timeout=timeout_sec)
        except Exception as exc:  # noqa: BLE001 — 길 하나를 못 찾아도 나머지 추천은 이어 간다
            warn("[AS-REC] 경로 계산 예외: %s", exc)
            info = {"status": "error", "message": str(exc)}
        routes[(job.target_index, order_id)] = info

    if not jobs:
        return routes
    workers = max(min(concurrency, len(jobs)), 1)
    with phase("asrec_routes"), ThreadPoolExecutor(max_workers=workers) as executor:
        for future in [executor.submit(find, job) for job in jobs]:
            try:
                future.result()
            except Exception as exc:  # noqa: BLE001 — 일 하나가 실패해도 나머지 추천은 이어 간다
                warn("[AS-REC] 경로 워커 실패: %s", exc)
    return routes


def _recommendation_row(
    ranked: _Ranked,
    target: dict[str, Any],
    workers: list,
    score_text: str,
    distance_km: float | None = None,
    duration_min: int | None = None,
) -> dict[str, Any]:
    """추천 한 줄. 길 거리를 넘기지 않으면 길을 못 찾아 대신 고른 줄이 된다."""
    candidate = ranked.candidate
    current_visit = (candidate.get("current_visit_date") or "").strip()
    return {
        "as_order_id": int(candidate["order_id"]),
        "customer_name": candidate.get("customer_name") or "",
        "address": (candidate.get("address") or "").strip(),
        "current_visit_date": current_visit,
        "as_content_text": candidate.get("as_content_text") or "",
        "as_content_html": candidate.get("as_content_html") or "",
        "lat": float(ranked.lat),
        "lng": float(ranked.lng),
        "route_distance_km": distance_km,
        "route_duration_min": duration_min,
        "straight_distance_km": round(ranked.straight_km, 2),
        "score_text": score_text,
        "as_info_id": candidate.get("as_info_id"),
        "will_apply_workers": list(workers),
        "will_apply_date": target.get("target_date") or "",
        "already_scheduled": bool(current_visit),
        "fallback": distance_km is None,
        "sort_date": candidate.get("sort_date") or "9999-99-99",
    }


def _rows_within_drive(
    found: list[tuple[_Ranked, dict[str, Any]]], target: dict[str, Any], workers: list, duration_limit_min: int
) -> list[dict[str, Any]]:
    """차로 정한 시간 안에 갈 수 있는 후보의 추천 줄. 시간 · 거리 · 날짜 · 번호 차례로 세운다."""
    rows = []
    for ranked, info in found:
        duration = int(info.get("duration_min") or 0)
        distance = float(info.get("distance_km") or 0)
        if duration <= duration_limit_min:
            text = f"실제 {distance}km / {duration}분, 출고일에 함께 배정 가능"
            rows.append(_recommendation_row(ranked, target, workers, text, distance, duration))
    rows.sort(
        key=lambda row: (
            row["route_duration_min"] or 9999,
            row["route_distance_km"] or 9999,
            row["sort_date"],
            row["as_order_id"],
        )
    )
    return rows


def _rows_by_address(
    ranked: list[_Ranked], target: dict[str, Any], workers: list, limit: int
) -> list[dict[str, Any]]:
    """길을 하나도 못 찾았을 때 주소에 겹치는 낱말이 많고 직선거리가 가까운 후보로 대신한다."""
    target_address = (target.get("address") or "").strip()
    scored = [(_token_overlap_score(target_address, (row.candidate.get("address") or "").strip()), row) for row in ranked]
    scored.sort(key=lambda pair: (-pair[0], pair[1].straight_km, pair[1].candidate["order_id"]))
    text = "실제거리/소요시간 확인 불가 (직선·주소 유사도 기준)"
    return [
        _recommendation_row(row, target, workers, text)
        for overlap, row in scored[:limit]
        if overlap > 0 or row.straight_km > 0
    ]


def _target_answer(
    target: dict[str, Any],
    start: tuple[float | None, float | None],
    ranked: list[_Ranked],
    routes: dict[int, dict[str, Any]],
    *,
    limit: int,
    duration_limit_min: int,
    include_workers: bool,
) -> dict[str, Any]:
    """출고 줄 하나의 답. ``routes`` 는 이 출고지에서 찾은 길을 후보 주문 번호로 담은 것이다."""
    workers = list(target.get("workers") or []) if include_workers else []
    answer: dict[str, Any] = {
        "order_id": int(target["order_id"]),
        "customer_name": target.get("customer_name") or "",
        "address": (target.get("address") or "").strip(),
        "target_date": target.get("target_date") or "",
        "workers": workers,
        "recommendations": [],
        "linked_as_schedules": [],
        "message": "",
    }
    if None in start:
        answer["message"] = "출고 주소 좌표를 확인할 수 없어 추천하지 않았습니다."
        return answer
    answer["lat"], answer["lng"] = float(start[0]), float(start[1])

    paired = [(row, routes.get(int(row.candidate["order_id"]))) for row in ranked]
    found = [(row, info) for row, info in paired if info and info.get("status") == "success"]
    rows = _rows_within_drive(found, target, workers, duration_limit_min)[:limit]
    if not rows and found:
        answer["message"] = "실제 이동 시간이 조건(30분 이하)을 만족하는 인근 AS가 없습니다."
    elif not rows:
        rows = _rows_by_address(ranked, target, workers, limit)
    answer["recommendations"] = rows
    return answer


def _other_date_warnings(answers: list[dict[str, Any]], reference_date: str | None) -> list[str]:
    """화면 기준일과 시공일이 다른 출고 줄을 알리는 글."""
    reference = str(reference_date or "").strip()
    if not reference:
        return []
    rows = [(row.get("order_id"), str(row.get("target_date") or "").strip()) for row in answers]
    return [
        f"출고 #{order_id}: 화면 기준일({reference})과 주문 시공일({day})이 다를 수 있습니다."
        for order_id, day in rows
        if day and day != reference
    ]


def recommend_nearby_schedules_for_targets(
    *,
    converter: FOMSAddressConverter,
    targets: list[dict[str, Any]],
    candidates: list[dict[str, Any]],
    per_target_limit: int = 2,
    duration_limit_min: int = 30,
    route_candidates_per_target: int = 10,
    max_targets_per_request: int = 5,
    max_route_calls_per_request: int = 50,
    route_timeout_sec: float = 3.0,
    reference_date: str | None = None,
    include_workers: bool = False,
    route_worker_concurrency: int = 5,
    log_warning: Callable[..., None] | None = None,
    route_provider: Callable[..., Any] | None = None,
) -> dict[str, Any]:
    """출고 줄마다 함께 갈 만한 가까운 AS 를 고른다."""
    warn = log_warning or _LOGGER.warning
    active = targets[:max_targets_per_request]
    warnings = [] if len(targets) <= max_targets_per_request else [
        f"출고 기준 건이 {max_targets_per_request}건을 초과하여 앞선 {max_targets_per_request}건만 처리했습니다."
    ]
    with phase("asrec_geocode"):
        geo_map = _batch_geocode_unique_addresses(_addresses_needing_geocode(active, candidates), converter, warn)
    starts = [_entity_lat_lng(target, geo_map) for target in active]
    ranked_by_target = [_rank_by_straight_line(start, candidates, geo_map) for start in starts]

    jobs, partial = _pick_route_jobs(
        starts, ranked_by_target, route_candidates_per_target, max_route_calls_per_request
    )
    provider = route_provider or converter.calculate_route
    routes = _find_routes(jobs, provider, route_timeout_sec, route_worker_concurrency, warn)
    answers = [
        _target_answer(
            target, starts[index], ranked_by_target[index],
            {order_id: info for (at, order_id), info in routes.items() if at == index},
            limit=per_target_limit, duration_limit_min=duration_limit_min, include_workers=include_workers,
        )
        for index, target in enumerate(active)
    ]
    return {
        "targets": answers,
        "partial": partial,
        "warnings": warnings + _other_date_warnings(answers, reference_date),
    }
