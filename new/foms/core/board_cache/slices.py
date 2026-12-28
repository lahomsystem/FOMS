"""목록 화면이 셈한 것을 Redis 에 담아 두고 읽으며, 주문이 바뀌면 비운다."""

from __future__ import annotations

import json
import logging
import os
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, Final, TypeVar

from sqlalchemy import event
from sqlalchemy.orm import Session

from foms.core.board_cache.connection import (
    CACHE_KEY_PREFIX,
    KEY_VERSION,
    TTL_ASSIGNEE_OPTIONS_LOOKUP,
    TTL_ATTACHMENT_COUNT_MAP,
    TTL_PANEL_ROWS,
    TTL_PAYLOAD_ASSEMBLY,
    TTL_SUMMARY_COUNTS,
    build_dashboard_cache_key,
    get_dashboard_redis,
    is_dashboard_micro_cache_enabled,
    reset_dashboard_cache_runtime_for_tests,
)
from foms.core.board_cache.families import (
    ALL_DASHBOARD_FAMILIES,
    ATTACHMENT_DASHBOARD_FAMILIES,
    DASHBOARD_FAMILY_CONSTRUCTION,
    DASHBOARD_FAMILY_DRAWING,
    DASHBOARD_FAMILY_HISTORY,
    DASHBOARD_FAMILY_MEASUREMENT,
    DASHBOARD_FAMILY_ORDERS,
    DASHBOARD_FAMILY_PRODUCTION,
    DASHBOARD_FAMILY_SHIPMENT,
    MUTATION_CACHE_INTENT_KEY,
    dashboard_families_for_mutation_intent,
    dashboard_families_for_schedule_change,
    stage_code_to_dashboard_family,
)
from foms.core.board_cache.observe import format_slice_observations, record_slice_observation
from foms.core.board_cache.order_save import (
    CONSTRUCTION_SUMMARY_STAGE_CODES,
    DASHBOARD_DATE_WINDOW_DAYS,
    PRODUCTION_SUMMARY_STAGE_CODES,
    dashboard_families_for_order_save,
    order_dashboard_cache_axes,
)
from foms.core.board_cache.sweep import clear_family

logger = logging.getLogger("foms.services.common.dashboard_cache")
T = TypeVar("T")

# 옛 이름 foms.services.common.dashboard_cache 가 이 모듈이라, 다른 파일의 이름도 여기서 함께 내보낸다.
__all__ = [
    "KEY_VERSION",
    "CACHE_KEY_PREFIX",
    "TTL_SUMMARY_COUNTS",
    "TTL_PANEL_ROWS",
    "TTL_ATTACHMENT_COUNT_MAP",
    "TTL_ASSIGNEE_OPTIONS_LOOKUP",
    "TTL_PAYLOAD_ASSEMBLY",
    "is_dashboard_micro_cache_enabled",
    "build_dashboard_cache_key",
    "format_slice_observations",
    "get_dashboard_redis",
    "get_or_compute_dashboard_slice",
    "record_slice_observation",
    "invalidate_dashboard_family",
    "invalidate_dashboard_families",
    "invalidate_order_dashboard_families",
    "stage_code_to_dashboard_family",
    "invalidate_all_dashboard_slice_caches",
    "invalidate_dashboard_caches_after_delete_transition",
    "order_dashboard_cache_axes",
    "dashboard_families_for_order_save",
    "invalidate_dashboard_families_for_order_save",
    "dashboard_families_for_schedule_change",
    "CONSTRUCTION_SUMMARY_STAGE_CODES",
    "PRODUCTION_SUMMARY_STAGE_CODES",
    "DASHBOARD_DATE_WINDOW_DAYS",
    "dashboard_families_for_mutation_intent",
    "register_dashboard_cache_invalidation_listener",
    "MUTATION_CACHE_INTENT_KEY",
    "reset_dashboard_cache_runtime_for_tests",
    "ALL_DASHBOARD_FAMILIES",
    "ATTACHMENT_DASHBOARD_FAMILIES",
    "DASHBOARD_FAMILY_ORDERS",
    "DASHBOARD_FAMILY_MEASUREMENT",
    "DASHBOARD_FAMILY_SHIPMENT",
    "DASHBOARD_FAMILY_CONSTRUCTION",
    "DASHBOARD_FAMILY_HISTORY",
    "DASHBOARD_FAMILY_PRODUCTION",
    "DASHBOARD_FAMILY_DRAWING",
]

# Singleflight(캐시 stampede 방지): TTL 만료 순간 동시 요청이 전부 재계산해 DB로
# 몰리는 herd를 막는다. miss 시 짧은 Redis 락을 잡은 요청만 계산하고, 나머지는
# 잠깐 대기하며 채워진 캐시를 읽는다. Redis에 락 API가 없거나 오류면 fail-open
# (락 없이 계산) — 절대 무한 대기하지 않는다(사용자 응답 지연 금지).
_SINGLEFLIGHT_LOCK_TTL_S: Final[int] = 10
_SINGLEFLIGHT_WAIT_MAX_S: Final[float] = 3.0
_SINGLEFLIGHT_POLL_S: Final[float] = 0.05

#: 읽을 것이 없다는 표. 캐시에 담긴 값이 null 일 수도 있어 None 과 가른다.
_ABSENT: Final = object()


def _json_dumps_dto(value: Any) -> str:
    """DTO를 JSON 문자열로 직렬화 (캐시 저장용)."""
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _json_loads_dto(raw: str) -> Any:
    return json.loads(raw)


def _release_singleflight_lock(r: Any, lock_key: str, lock_token: str) -> None:
    """singleflight 락을 **소유 토큰이 일치할 때만** 해제(best-effort, 실패 무시).

    lock_token이 빈 문자열이면(락 미획득/미지원) 아무 것도 하지 않는다. 토큰 비교로
    자신이 잡은 락만 지워, 팔로워가 리더의 락을 실수로 지우는 것을 방지한다.
    """
    if not lock_token:
        return
    try:
        if r.get(lock_key) == lock_token:
            r.delete(lock_key)
    except Exception:  # noqa: BLE001, S110 — 못 풀어도 락은 정한 시간이 지나면 저절로 풀린다
        pass  # failopen: intentional: 분산 락 해제 best-effort; Redis 오류 시 TTL 만료


@dataclass(frozen=True)
class _Slice:
    """읽을 조각 하나: 캐시 이름과 로그에 남길 이름."""

    cache_key: str
    key_suffix: str
    page: str
    name: str

    def report(self, result: str, compute_ms: int, cache: str = "on") -> None:
        logger.info(
            "[DashCache] page=%s slice=%s result=%s compute_ms=%s key_suffix=%s cache=%s",
            self.page,
            self.name,
            result,
            compute_ms,
            self.key_suffix,
            cache,
        )
        record_slice_observation(self.name, result, compute_ms)


def get_or_compute_dashboard_slice(
    cache_key: str,
    ttl_seconds: int,
    compute: Callable[[], T],
    *,
    page: str,
    slice_name: str,
) -> T:
    """
    캐시 hit 시 역직렬화 값 반환, miss/장애 시 compute() 결과를 저장 후 반환.

    - 캐시 비활성/Redis 없음/오류 시 항상 compute()만 사용.
    - 저장 값은 JSON으로 round-trip 가능한 DTO여야 함 (그렇지 않으면 저장 생략 + 경고).
    - hit/miss 외 **compute_ms**를 info 로그로 남긴다 (관측용).
    """
    target = _Slice(cache_key, cache_key.rsplit(":", 1)[-1], page, slice_name)
    r = get_dashboard_redis() if is_dashboard_micro_cache_enabled() else None
    if r is None:
        return _compute(target, compute, "bypass", "off")
    ttl = max(int(ttl_seconds), 1)

    ready = _read(r, target)
    if ready is not _ABSENT:
        return ready
    lock_key = f"{cache_key}:sf"
    got_lock, lock_token = _take_singleflight_lock(r, lock_key)
    if not got_lock:
        ready = _wait_for_leader(r, target)
        if ready is not _ABSENT:
            return ready
        # 기다려도 채워지지 않으면 직접 계산한다(사용자를 무한정 세워 두지 않는다).
    computed = _compute(target, compute, "miss", "on")
    _store(r, target, ttl, computed)
    _release_singleflight_lock(r, lock_key, lock_token)
    return computed


def _compute(target: _Slice, compute: Callable[[], T], result: str, cache: str) -> T:
    t0 = time.perf_counter()
    out = compute()
    target.report(result, int((time.perf_counter() - t0) * 1000), cache)
    return out


def _decoded(target: _Slice, cached: str, result: str) -> Any:
    out = _json_loads_dto(cached)
    target.report(result, 0)
    return out


def _read(r: Any, target: _Slice) -> Any:
    """담긴 값. 없거나 읽지 못하면 ``_ABSENT``."""
    try:
        cached = r.get(target.cache_key)
    except Exception as exc:  # noqa: BLE001 — Redis 가 끊겨도 화면은 직접 셈해서 뜬다
        logger.warning("[DashCache] redis get failed, bypass: %s", exc, exc_info=True)
        return _ABSENT
    if cached is None:
        return _ABSENT
    try:
        return _decoded(target, cached, "hit")
    except Exception as exc:  # noqa: BLE001 — 담긴 값이 깨졌으면 버리고 다시 셈한다
        logger.warning("[DashCache] deserialize failed, recomputing: %s", exc, exc_info=True)
        return _ABSENT


def _take_singleflight_lock(r: Any, lock_key: str) -> tuple[bool, str]:
    """(계산해도 되는지, 풀 때 쓸 토큰). 락을 걸 수 없으면 토큰 없이 계산한다."""
    lock_token = os.urandom(8).hex()
    try:
        got_lock = bool(r.set(lock_key, lock_token, nx=True, ex=_SINGLEFLIGHT_LOCK_TTL_S))
    except Exception:  # noqa: BLE001 — 락을 못 걸면 여럿이 함께 셈할 뿐 답은 같다
        return True, ""
    # 팔로워는 락을 소유하지 않으므로 풀 토큰도 없다.
    return got_lock, lock_token if got_lock else ""


def _wait_for_leader(r: Any, target: _Slice) -> Any:
    """먼저 온 요청이 캐시를 채우기를 잠깐 기다려 읽는다. 못 읽으면 ``_ABSENT``.

    gevent monkey-patch 하에서 time.sleep은 그린렛 양보라 워커를 막지 않는다.
    """
    deadline = time.perf_counter() + _SINGLEFLIGHT_WAIT_MAX_S
    while time.perf_counter() < deadline:
        time.sleep(_SINGLEFLIGHT_POLL_S)
        try:
            cached = r.get(target.cache_key)
            if cached is not None:
                return _decoded(target, cached, "hit_sf")
        except Exception:  # noqa: BLE001 — 읽지 못하면 더 기다리지 않고 직접 셈한다
            return _ABSENT
    return _ABSENT


def _store(r: Any, target: _Slice, ttl: int, computed: Any) -> None:
    try:
        payload = _json_dumps_dto(computed)
        # round-trip 검증 — ORM 등 비직렬화 객체가 섞이면 캐시하지 않음
        _json_loads_dto(payload)
    except (TypeError, ValueError) as exc:
        logger.warning("[DashCache] value not JSON-serializable, skip cache: %s", exc, exc_info=True)
        return
    try:
        r.setex(target.cache_key, ttl, payload)
        logger.debug(
            "[DashCache] stored page=%s slice=%s key_suffix=%s ttl=%s",
            target.page,
            target.name,
            target.key_suffix,
            ttl,
        )
    except Exception as exc:  # noqa: BLE001 — 담지 못해도 셈한 답은 그대로 돌려준다
        logger.warning("[DashCache] redis set failed (response still returned): %s", exc, exc_info=True)


def invalidate_dashboard_family(family: str) -> int:
    """
    ``foms:dashcache:v1:<family>:*`` 패턴 키 삭제. commit 성공 후에만 호출할 것.

    Returns:
        삭제한 키 개수 (대략치).
    """
    family_n = str(family).strip()
    if not family_n:
        return 0
    if not is_dashboard_micro_cache_enabled():
        return 0
    r = get_dashboard_redis()
    if r is None:
        return 0

    return clear_family(r, family_n)


def invalidate_dashboard_families(*families: str) -> int:
    """여러 family를 한 번에 무효화(중복 제거). commit 성공 후에만 호출할 것.

    Tier B/C/D 및 도메인-스코프 mutation이 broad 대신 필요한 family만 지우도록 하는
    배치 진입점. 빈 문자열/중복은 무시한다.

    Args:
        *families: 무효화할 family 문자열들(DASHBOARD_FAMILY_* 상수 사용 권장).

    Returns:
        삭제한 키 개수 합(대략치).
    """
    seen: set[str] = set()
    total = 0
    for fam in families:
        fam_n = str(fam).strip()
        if not fam_n or fam_n in seen:
            continue
        seen.add(fam_n)
        total += invalidate_dashboard_family(fam_n)
    return total


def invalidate_order_dashboard_families(order: Any, extra: tuple[str, ...] = ()) -> int:
    """단일 주문 mutation 후, ``orders`` + 주문 현재 단계 family(+extra)만 무효화.

    주문의 ``erp_stage_code``(workflow.stage 동기 컬럼)로 도메인 family를 매핑한다.
    stage가 None/미매핑이면 stale이 최악이므로 안전하게 **전체(broad)** 무효화로
    폴백한다. 출고일/완료 등 특정 필드가 걸린 경우 호출부가 ``extra``로 shipment/
    history 등을 추가한다.

    Args:
        order: erp_stage_code 속성을 갖는 Order 객체.
        extra: 추가로 무효화할 family(예: 출고일 변경 시 shipment).

    Returns:
        삭제한 키 개수 합(대략치).
    """
    stage_code = getattr(order, "erp_stage_code", None)
    family = stage_code_to_dashboard_family(stage_code)
    if family is None:
        # 단계 미상/미매핑 → 어느 탭에 나타날지 알 수 없으므로 broad.
        return invalidate_all_dashboard_slice_caches()
    families = [DASHBOARD_FAMILY_ORDERS, family, *extra]
    return invalidate_dashboard_families(*families)


def invalidate_all_dashboard_slice_caches() -> int:
    """
    ``orders`` / ``measurement`` / ``shipment`` / ``construction`` / ``history`` /
    ``production`` / ``drawing`` 대시보드 read-slice 캐시를 한 번에 무효화.

    DB commit이 성공한 뒤에만 호출할 것.
    """
    total = 0
    for fam in ALL_DASHBOARD_FAMILIES:
        total += invalidate_dashboard_family(fam)
    return total


def _clear_as_recommendations(reason: str) -> None:
    from foms.services.shipment_as_recommendation_cache import (  # noqa: PLC0415 — 그 파일이 이 파일을 부른다
        invalidate_shipment_as_recommendation_cache,
    )

    invalidate_shipment_as_recommendation_cache(reason=reason)


def invalidate_dashboard_caches_after_delete_transition(reason: str) -> int:
    """주문 soft delete/복원 직후 대시보드 read-slice + AS 추천 캐시를 무효화한다.

    삭제/복원은 주문이 **모든** 탭에서 사라지거나 다시 나타나는 전이다. stage family로
    좁히면 다른 대시보드(실측 패널 카운트 등)에 유령 행이 TTL(최대 300초) 동안 남는다
    (삭제한 주문이 실측 날짜별 집계에 계속 잡힌다). 그래서 status 변경과 동일하게 broad
    무효화로 처리한다(삭제/복원은 저빈도 이벤트라 재계산 비용보다 stale 비용이 크다).

    DB commit이 성공한 뒤에만 호출할 것.

    Args:
        reason: AS 추천 캐시 무효화 로그에 남길 사유(예: ``"order_delete"``).

    Returns:
        삭제한 대시보드 슬라이스 키 개수(대략치).
    """
    total = invalidate_all_dashboard_slice_caches()
    _clear_as_recommendations(reason)
    return total


def invalidate_dashboard_families_for_order_save(
    before: Mapping[str, Any] | None,
    after: Mapping[str, Any] | None,
) -> int:
    """단건 주문 저장 커밋 뒤 :func:`dashboard_families_for_order_save` 범위만 비운다.

    DB commit이 성공한 뒤에만 호출할 것.

    Returns:
        삭제한 키 개수 합(대략치).
    """
    families = dashboard_families_for_order_save(before, after)
    if families == ALL_DASHBOARD_FAMILIES:
        return invalidate_all_dashboard_slice_caches()
    return invalidate_dashboard_families(*families)


def register_dashboard_cache_invalidation_listener() -> None:
    """canonical order mutation commit 직후 dashboard 캐시를 자동 무효화하도록 배선한다.

    라우트마다 손으로 ``invalidate_*`` 를 부르면, 빠뜨렸을 때 삭제/단계 이동이 최대
    TTL(300초)만큼 숫자판에 남는다. ``revision.execute_order_mutation`` 이 남긴
    intent 를 ``after_commit`` 에서 소비하므로, 엔진을 경유하는 **모든** 경로가 경로별
    배선 없이 커버된다.

    ``after_soft_rollback`` 에서 intent 를 폐기해 롤백된 트랜잭션의 의도가 다음
    트랜잭션으로 새지 않게 한다.
    """
    @event.listens_for(Session, "after_commit")
    def _dashcache_after_order_mutation(session):  # pragma: no cover - 배선은 통합 테스트로 검증
        intent = session.info.pop(MUTATION_CACHE_INTENT_KEY, None)
        if not intent:
            return
        try:
            families = dashboard_families_for_mutation_intent(intent)
            invalidate_dashboard_families(*families)
            if intent.get("broad"):
                _clear_as_recommendations("order_mutation")
        except Exception:  # noqa: BLE001 — 캐시를 못 비웠다고 이미 커밋된 업무 변경을 되돌릴 수는 없다
            logger.warning("[DashCache] mutation invalidate failed", exc_info=True)

    @event.listens_for(Session, "after_soft_rollback")
    def _dashcache_drop_intent(session, previous_transaction):  # pragma: no cover
        session.info.pop(MUTATION_CACHE_INTENT_KEY, None)
