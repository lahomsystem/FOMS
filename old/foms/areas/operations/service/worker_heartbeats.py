"""워커 심박을 종류마다 판정해 요약한다."""

from __future__ import annotations

from typing import Any

from foms.services.sidefx_worker import (
    NIGHTLY_PHASE_RUNNING,
    NIGHTLY_RUNNING_LIMIT_SECONDS,
    ReadinessThresholds,
    WORKER_KINDS,
    WORKER_KIND_NIGHTLY_CRON,
    WORKER_KIND_SPECS,
    evaluate_readiness,
)


def _nightly_failures(observed: dict[str, Any] | None) -> list[dict[str, Any]]:
    """밤 작업에서 실패한 단계가 있거나 너무 오래 돌고 있으면 그 까닭을 준다.

    돌지 않았거나 심박이 끊긴 것은 ``evaluate_readiness`` 가 잡으므로 여기서는 보지 않는다.
    """
    if observed is None:
        return []
    meta = observed.get("metadata") or {}
    out: list[dict[str, Any]] = []
    failed = meta.get("failed_steps") or []
    if failed:
        out.append({"check": "nightly_failed_steps", "kind": WORKER_KIND_NIGHTLY_CRON,
                    "detail": ", ".join(str(x) for x in failed)})
    age = int(observed.get("age_seconds") or 0)
    if meta.get("phase") == NIGHTLY_PHASE_RUNNING and age >= NIGHTLY_RUNNING_LIMIT_SECONDS:
        out.append({"check": "nightly_running_too_long", "kind": WORKER_KIND_NIGHTLY_CRON,
                    "detail": age, "limit": NIGHTLY_RUNNING_LIMIT_SECONDS})
    return out


def summarize_heartbeats(
    observations: dict[str, Any], thresholds: ReadinessThresholds | None = None
) -> dict[str, Any]:
    """읽어 온 심박을 워커 종류마다 판정하고, 모두 정상인지 결론을 낸다.

    결론은 서버에서 손으로 돌리는 점검 도구와 같은 ``evaluate_readiness`` 로 내므로
    심박뿐 아니라 밀린 일과 죽은 일까지 본다. 여기에 밤 작업이 잘 돌았는지를 더한다.

    Args:
        observations: ``collect_readiness_observations`` 가 읽어 온 값.
        thresholds: 얼마나 늦으면 멈춘 것으로 볼지. 비우면 기본값을 쓴다.

    Returns:
        종류마다의 판정 ``kinds`` · 멈춘 종류 ``not_ready`` · 등록부에 없는 종류 ``unknown_kinds`` ·
        결론 ``ready`` · 까닭 ``failures`` · 밀린 일과 죽은 일의 수.
    """
    thresholds = thresholds or ReadinessThresholds()
    heartbeats = observations.get("heartbeats", {}) or {}
    unknown = sorted(kind for kind in heartbeats if kind not in WORKER_KIND_SPECS)
    # 밤 작업은 줄이 없어도 판정해야 돌지 않은 날이 드러난다.
    judged = sorted(set(WORKER_KINDS) | {WORKER_KIND_NIGHTLY_CRON} | (set(heartbeats) - set(unknown)))
    kinds = {kind: _judge_kind(kind, heartbeats.get(kind), thresholds) for kind in judged}

    nightly = kinds[WORKER_KIND_NIGHTLY_CRON]
    nightly_failures = _nightly_failures(heartbeats.get(WORKER_KIND_NIGHTLY_CRON))
    if nightly_failures and nightly["ready"]:
        nightly.update(ready=False, reason=nightly_failures[0]["check"])

    not_ready = sorted(kind for kind, judgement in kinds.items() if not judgement["ready"])
    failures = list(evaluate_readiness(observations, thresholds, kinds=judged).failures) + nightly_failures
    return {
        "kinds": kinds,
        "not_ready": not_ready,
        "not_ready_count": len(not_ready),
        "unknown_kinds": unknown,
        "ready": not failures and not unknown,
        "failures": failures,
        "oldest_pending_lag": observations.get("oldest_pending_lag"),
        "dead_count": int(observations.get("dead_count") or 0),
    }


def _judge_kind(kind: str, observed: dict[str, Any] | None, thresholds: ReadinessThresholds) -> dict[str, Any]:
    """워커 한 종류의 심박이 정해진 시간 안에 왔는지 판정한다."""
    declared = (observed or {}).get("interval_seconds")
    limit = thresholds.heartbeat_age_limit(kind, declared)
    if observed is None:
        return {
            "age_seconds": None, "interval_seconds": None, "limit_seconds": limit,
            "ready": False, "reason": "missing", "required": True,
        }
    age = int(observed.get("age_seconds") or 0)
    judgement = {
        "age_seconds": age,
        "interval_seconds": declared,
        "limit_seconds": limit,
        "ready": age < limit,
        "reason": "ok" if age < limit else "stale",
        "required": kind in WORKER_KINDS or kind == WORKER_KIND_NIGHTLY_CRON,
    }
    if kind == WORKER_KIND_NIGHTLY_CRON:
        meta = observed.get("metadata") or {}
        judgement.update(
            phase=meta.get("phase"),
            failed_steps=list(meta.get("failed_steps") or []),
            step_count=meta.get("step_count"),
            duration_seconds=meta.get("duration_seconds"),
        )
    return judgement
