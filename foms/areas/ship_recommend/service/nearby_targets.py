"""출고 줄 여럿에 가까운 AS 를 한꺼번에 추천한다."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Callable

from foms.areas.ship_recommend.service.nearby import _geocode_region_prefixes
from foms.areas.ship_recommend.service.nearby_items import (
    _LOGGER,
    GEOCODE_WORKERS,
    haversine_km,
)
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
        except Exception as exc:
            warn("[AS-REC] geocode 실패 (%s): %s", addr, exc)
            out[addr] = (None, None)

    with ThreadPoolExecutor(max_workers=min(GEOCODE_WORKERS, len(unique) or 1)) as ex:
        futs = [ex.submit(one, a) for a in unique]
        for fut in as_completed(futs):
            try:
                fut.result()
            except Exception as exc:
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
    """Batch AS recommendations for shipment dashboard targets (spec §2.2–2.4)."""
    warn = log_warning or _LOGGER.warning
    warnings: list[str] = []
    partial = False
    active = targets[:max_targets_per_request]
    if len(targets) > max_targets_per_request:
        warnings.append(
            f"출고 기준 건이 {max_targets_per_request}건을 초과하여 앞선 {max_targets_per_request}건만 처리했습니다."
        )

    addr_set = _addresses_needing_geocode(active, candidates)

    with phase("asrec_geocode"):
        geo_map = _batch_geocode_unique_addresses(addr_set, converter, warn)

    jobs: list[tuple[int, dict[str, Any], float, float, float, float, float]] = []
    budget = max_route_calls_per_request
    ranked_by_target: dict[int, list[tuple[float, dict[str, Any], float, float]]] = {}

    for t_idx, tgt in enumerate(active):
        slat, slng = _entity_lat_lng(tgt, geo_map)
        if slat is None or slng is None:
            ranked_by_target[t_idx] = []
            continue
        ranked: list[tuple[float, dict[str, Any], float, float]] = []
        for cand in candidates:
            if (cand.get("current_visit_date") or "").strip():
                continue
            caddr = (cand.get("address") or "").strip()
            if not caddr:
                continue
            elat, elng = _entity_lat_lng(cand, geo_map)
            if elat is None or elng is None:
                continue
            skm = haversine_km(slat, slng, elat, elng)
            ranked.append((skm, cand, elat, elng))
        ranked.sort(key=lambda row: row[0])
        ranked_by_target[t_idx] = ranked
        for skm, cand, elat, elng in ranked[:route_candidates_per_target]:
            if budget <= 0:
                partial = True
                break
            jobs.append((t_idx, cand, slat, slng, elat, elng, skm))
            budget -= 1
        if budget <= 0 and t_idx < len(active) - 1:
            partial = True

    route_by_pair: dict[tuple[int, int], dict[str, Any]] = {}

    provider = route_provider or converter.calculate_route

    def run_route(
        job: tuple[int, dict[str, Any], float, float, float, float, float],
    ) -> None:
        t_idx, cand, slat, slng, elat, elng, skm = job
        oid = int(cand["order_id"])
        try:
            info = provider(
                slat, slng, elat, elng, timeout=route_timeout_sec
            )
        except Exception as exc:
            warn("[AS-REC] 경로 계산 예외: %s", exc)
            info = {"status": "error", "message": str(exc)}
        route_by_pair[(t_idx, oid)] = {"straight_km": skm, "route": info}

    if jobs:
        workers = min(route_worker_concurrency, len(jobs))
        with phase("asrec_routes"), ThreadPoolExecutor(max_workers=max(workers, 1)) as executor:
            futs = [executor.submit(run_route, j) for j in jobs]
            for fut in as_completed(futs):
                try:
                    fut.result()
                except Exception as exc:
                    warn("[AS-REC] 경로 워커 실패: %s", exc)

    out_targets: list[dict[str, Any]] = []

    for t_idx, tgt in enumerate(active):
        tgt_address = (tgt.get("address") or "").strip()
        slat, slng = _entity_lat_lng(tgt, geo_map)
        base = {
            "order_id": int(tgt["order_id"]),
            "customer_name": tgt.get("customer_name") or "",
            "address": tgt_address,
            "target_date": tgt.get("target_date") or "",
            "workers": (list(tgt.get("workers") or []) if include_workers else []),
            "recommendations": [],
            "linked_as_schedules": [],
            "message": "",
        }
        if slat is None or slng is None:
            base["message"] = "출고 주소 좌표를 확인할 수 없어 추천하지 않았습니다."
            out_targets.append(base)
            continue
        base["lat"] = float(slat)
        base["lng"] = float(slng)

        ranked = ranked_by_target.get(t_idx) or []
        raw_recs: list[dict[str, Any]] = []
        for skm, cand, elat, elng in ranked:
            oid = int(cand["order_id"])
            payload = route_by_pair.get((t_idx, oid))
            if not payload:
                continue
            info = payload["route"]
            cur_visit = (cand.get("current_visit_date") or "").strip()
            if info.get("status") == "success":
                dur = int(info.get("duration_min") or 0)
                dist = float(info.get("distance_km") or 0)
                if dur > duration_limit_min:
                    continue
                raw_recs.append(
                    {
                        "as_order_id": oid,
                        "customer_name": cand.get("customer_name") or "",
                        "address": (cand.get("address") or "").strip(),
                        "current_visit_date": cur_visit,
                        "as_content_text": cand.get("as_content_text") or "",
                        "as_content_html": cand.get("as_content_html") or "",
                        "lat": float(elat),
                        "lng": float(elng),
                        "route_distance_km": dist,
                        "route_duration_min": dur,
                        "straight_distance_km": round(payload["straight_km"], 2),
                        "score_text": f"실제 {dist}km / {dur}분, 출고일에 함께 배정 가능",
                        "as_info_id": cand.get("as_info_id"),
                        "will_apply_workers": list(base["workers"]),
                        "will_apply_date": tgt.get("target_date") or "",
                        "already_scheduled": bool(cur_visit),
                        "fallback": False,
                        "sort_date": cand.get("sort_date") or "9999-99-99",
                    }
                )

        def primary_sort_key(rec: dict[str, Any]) -> tuple:
            return (
                rec.get("route_duration_min") or 9999,
                rec.get("route_distance_km") or 9999,
                rec.get("sort_date") or "9999-99-99",
                rec["as_order_id"],
            )

        raw_recs.sort(key=primary_sort_key)
        chosen = raw_recs[:per_target_limit]

        # §2.4.15: token/straight fallback only when no route calculation succeeded
        # for this target. If any Kakao route returned success (even duration > cap),
        # do not show misleading "확인 불가" rows or discard known metrics.
        if not chosen and ranked:
            any_route_success = False
            for skm, cand, _elat, _elng in ranked:
                oid = int(cand["order_id"])
                payload = route_by_pair.get((t_idx, oid))
                if not payload:
                    continue
                if payload["route"].get("status") == "success":
                    any_route_success = True
                    break
            if any_route_success:
                base["message"] = (
                    "실제 이동 시간이 조건(30분 이하)을 만족하는 인근 AS가 없습니다."
                )
            else:
                fb2: list[tuple[int, float, dict[str, Any]]] = []
                for skm, cand, _elat, _elng in ranked:
                    tok = _token_overlap_score(
                        tgt_address, (cand.get("address") or "").strip()
                    )
                    fb2.append((tok, skm, cand))
                fb2.sort(key=lambda row: (-row[0], row[1], row[2]["order_id"]))
                for tok, skm, cand in fb2[:per_target_limit]:
                    if tok <= 0 and skm <= 0:
                        continue
                    elat, elng = _entity_lat_lng(cand, geo_map)
                    if elat is None or elng is None:
                        continue
                    cur_visit = (cand.get("current_visit_date") or "").strip()
                    chosen.append(
                        {
                            "as_order_id": int(cand["order_id"]),
                            "customer_name": cand.get("customer_name") or "",
                            "address": (cand.get("address") or "").strip(),
                            "current_visit_date": cur_visit,
                            "as_content_text": cand.get("as_content_text") or "",
                            "as_content_html": cand.get("as_content_html") or "",
                            "lat": float(elat),
                            "lng": float(elng),
                            "route_distance_km": None,
                            "route_duration_min": None,
                            "straight_distance_km": round(skm, 2),
                            "score_text": "실제거리/소요시간 확인 불가 (직선·주소 유사도 기준)",
                            "as_info_id": cand.get("as_info_id"),
                            "will_apply_workers": list(base["workers"]),
                            "will_apply_date": tgt.get("target_date") or "",
                            "already_scheduled": bool(cur_visit),
                            "fallback": True,
                            "sort_date": cand.get("sort_date") or "9999-99-99",
                        }
                    )

        base["recommendations"] = chosen
        out_targets.append(base)

    ref_norm = str(reference_date or "").strip()
    if ref_norm:
        for tgt_row in out_targets:
            td = str(tgt_row.get("target_date") or "").strip()
            if td and td != ref_norm:
                oid = tgt_row.get("order_id")
                warnings.append(
                    f"출고 #{oid}: 화면 기준일({ref_norm})과 주문 시공일({td})이 다를 수 있습니다."
                )

    return {
        "targets": out_targets,
        "partial": partial,
        "warnings": warnings,
    }
