"""모아 둔 측정값으로 날마다의 속도와 느려졌는지를 보고한다."""

from __future__ import annotations

import statistics
from typing import Any, Final, NamedTuple

from foms.areas.operations.service.rum_store import (
    ALLOWED_METRICS,
    BUCKET_COUNT,
    BUCKET_UPPER_BOUNDS_MS,
    build_rum_key,
    recent_kst_dates,
)

BUCKET_LOWER_BOUNDS_MS: Final[tuple[int, ...]] = (0,) + BUCKET_UPPER_BOUNDS_MS
#: 끝이 없는 마지막 칸의 끝으로 치는 값(ms). 분위수를 어림할 때만 쓴다.
OPEN_TOP_NOMINAL_MS: Final[int] = 10000

#: 최근 p95 가 그 앞의 가운데 값보다 이 배수만큼 크면 느려졌다고 본다.
REGRESSION_THRESHOLD: Final[float] = 1.5
#: 표본이 이보다 적은 날은 판정에 쓰지 않는다. 몇 건만으로는 값이 크게 튄다.
MIN_DAY_SAMPLES: Final[int] = 30
#: 아직 끝나지 않은 오늘은 판정에서 뺀다.
SKIP_TODAY_FOR_REGRESSION: Final[bool] = True

# 빠른 사무실 PC 가 쉬는 날에는 느린 휴대폰의 값만 남아 p95 가 저절로 오른다. 가운데 값(p50)은 그대로인데
# 표본만 크게 줄었다면 코드가 느려진 것이 아니라 쓰는 사람이 달라진 것으로 본다.
SAMPLE_SHIFT_P50_STABLE_MAX: Final[float] = 1.25
SAMPLE_SHIFT_VOLUME_MAX: Final[float] = 0.5

#: 판정할 최근 날수와, 견줄 그 앞의 날수.
RECENT_WINDOW: Final[int] = 2
BASELINE_WINDOW: Final[int] = 5
#: 견줄 날이 이보다 적으면 판정하지 않는다.
MIN_BASELINE_DAYS: Final[int] = 3


def histogram_from_hash(raw: dict[Any, Any] | None) -> list[int]:
    """Redis 에서 읽은 값을 칸마다의 수로 바꾼다. 읽을 수 없는 칸은 건너뛴다."""
    counts = [0] * BUCKET_COUNT
    for field, val in (raw or {}).items():
        try:
            idx = int(field)
            if 0 <= idx < BUCKET_COUNT:
                counts[idx] = int(val)
        except (TypeError, ValueError):
            continue
    return counts


def percentile_from_histogram(counts: list[int], q: float) -> float | None:
    """칸마다의 수로 분위수를 어림한다. 한 칸 안에서는 값이 고르게 퍼져 있다고 본다.

    Args:
        counts: 칸마다 센 수.
        q: 구할 자리. 0.95 면 백 번 가운데 다섯 번째로 느린 값이다.

    Returns:
        어림한 시간(ms). 표본이 없으면 None.
    """
    total = sum(counts)
    if total <= 0:
        return None
    target = q * total
    cum = 0.0
    for i, c in enumerate(counts):
        if c <= 0:
            continue
        prev = cum
        cum += c
        if cum >= target:
            lower = BUCKET_LOWER_BOUNDS_MS[i]
            upper = (
                BUCKET_UPPER_BOUNDS_MS[i]
                if i < len(BUCKET_UPPER_BOUNDS_MS)
                else OPEN_TOP_NOMINAL_MS
            )
            frac = (target - prev) / c
            return float(lower) + (float(upper) - float(lower)) * frac
    return None


class RegressionVerdict(NamedTuple):
    """느려졌는지 판정한 결과.

    Attributes:
        regressed: 느려졌으면 True, 아니면 False, 자료가 모자라면 None.
        recent_p95: 최근 며칠의 p95 가운데 값.
        baseline_p95: 그 앞 며칠의 p95 가운데 값.
        ratio: 최근 값을 앞의 값으로 나눈 배수.
    """

    regressed: bool | None
    recent_p95: float | None
    baseline_p95: float | None
    ratio: float | None


def p95_for_regression(p95: float | None, samples: int) -> float | None:
    """판정에 쓸 그날의 p95. 표본이 적은 날은 None 이다."""
    if p95 is None or samples < MIN_DAY_SAMPLES:
        return None
    return p95


def detect_regression(
    recent_p95: list[float | None],
    baseline_p95: list[float | None],
    threshold: float = REGRESSION_THRESHOLD,
) -> RegressionVerdict:
    """최근 며칠이 모두 그 앞의 가운데 값보다 ``threshold`` 배 넘게 느릴 때만 느려졌다고 본다.

    하루만 느렸거나 쓸 수 있는 날이 모자라면 느려졌다고 하지 않는다. 드문 값 하나로 경보가 울리는 것을 막는다.

    Args:
        recent_p95: 최근 며칠의 p95. 쓸 수 없는 날은 None.
        baseline_p95: 그 앞 며칠의 p95. 쓸 수 없는 날은 None.
        threshold: 몇 배부터 느려진 것으로 볼지.
    """
    recent_vals = [x for x in recent_p95 if x is not None]
    baseline_vals = [x for x in baseline_p95 if x is not None]
    if not recent_vals or not baseline_vals:
        return RegressionVerdict(None, None, None, None)
    recent_med = statistics.median(recent_vals)
    base_med = statistics.median(baseline_vals)
    if base_med <= 0:
        return RegressionVerdict(None, recent_med, base_med, None)
    ratio = recent_med / base_med
    # 하루만으로는 계속 느리다고 할 수 없다.
    if len(recent_vals) < RECENT_WINDOW or len(baseline_vals) < MIN_BASELINE_DAYS:
        return RegressionVerdict(None, recent_med, base_med, ratio)
    cutoff = base_med * threshold
    sustained = all(v >= cutoff for v in recent_vals)
    return RegressionVerdict(sustained, recent_med, base_med, ratio)


def detect_sample_shift(
    recent_rows: list[dict[str, Any]],
    baseline_rows: list[dict[str, Any]],
) -> bool:
    """p95 가 오른 까닭이 코드가 아니라 쓰는 사람이 달라진 데 있는지 본다.

    가운데 값(p50)은 거의 그대로인데 표본이 크게 줄었으면 True 다. 견줄 값이 없으면 False 다.

    Args:
        recent_rows: 최근 며칠의 ``day_stats``.
        baseline_rows: 그 앞 며칠의 ``day_stats``.
    """
    # p95 를 판정할 때와 똑같이 표본이 적은 날은 뺀다. 섞이면 가운데 값이 틀어진다.
    recent_ok = [r for r in recent_rows if int(r["samples"]) >= MIN_DAY_SAMPLES]
    base_ok = [r for r in baseline_rows if int(r["samples"]) >= MIN_DAY_SAMPLES]
    recent_p50 = [r["p50"] for r in recent_ok if r["p50"] is not None]
    base_p50 = [r["p50"] for r in base_ok if r["p50"] is not None]
    recent_n = [int(r["samples"]) for r in recent_ok]
    base_n = [int(r["samples"]) for r in base_ok]
    if not recent_p50 or not base_p50 or not recent_n or not base_n:
        return False
    base_p50_med = statistics.median(base_p50)
    base_n_med = statistics.median(base_n)
    if base_p50_med <= 0 or base_n_med <= 0:
        return False
    p50_stable = (
        statistics.median(recent_p50) <= base_p50_med * SAMPLE_SHIFT_P50_STABLE_MAX
    )
    volume_collapsed = (
        statistics.median(recent_n) <= base_n_med * SAMPLE_SHIFT_VOLUME_MAX
    )
    return p50_stable and volume_collapsed


def day_stats(redis_client: Any, date_str: str, metric: str) -> dict[str, Any]:
    """하루치 표본 수와 p50 · p95 를 준다. 표본이 없으면 p50 과 p95 는 None 이다."""
    raw = redis_client.hgetall(build_rum_key(date_str, metric))
    counts = histogram_from_hash(raw)
    return {
        "date": date_str,
        "samples": sum(counts),
        "p50": percentile_from_histogram(counts, 0.50),
        "p95": percentile_from_histogram(counts, 0.95),
    }


def _regression_day_offset() -> int:
    """판정을 며칠 전부터 시작할지. 오늘을 빼면 1 이다."""
    return 1 if SKIP_TODAY_FOR_REGRESSION else 0


def build_rum_report(redis_client: Any, days: int = 7) -> dict[str, Any]:
    """측정값마다 날짜별 속도와 느려졌는지를 모아 보고서를 만든다.

    Args:
        redis_client: 측정값이 쌓인 Redis 연결. 읽기만 한다.
        days: 며칠치를 볼지. 판정에 필요한 날수보다 적으면 그만큼 늘린다.

    Returns:
        ``days`` · ``metrics`` · ``regressed`` · ``warnings``. 하나라도 느려졌으면 ``regressed`` 가 참이다.
    """
    offset = _regression_day_offset()
    days = max(offset + RECENT_WINDOW + BASELINE_WINDOW, days)
    dates = recent_kst_dates(days)
    metrics: list[dict[str, Any]] = []
    warnings: list[str] = []
    for metric in sorted(ALLOWED_METRICS):
        daily = [day_stats(redis_client, date, metric) for date in dates]
        regression, verdict = _judge(daily[offset:])
        metrics.append({"metric": metric, "daily": daily, "regression": regression})
        if verdict.regressed:
            warnings.append(_warning(metric, verdict, regression["sample_shift"]))
    return {
        "days": days,
        "metrics": metrics,
        "regressed": any(m["regression"]["regressed"] and not m["regression"]["sample_shift"] for m in metrics),
        "warnings": warnings,
    }


def _judge(rows: list[dict[str, Any]]) -> tuple[dict[str, Any], RegressionVerdict]:
    """최근 며칠을 그 앞 며칠과 견준다. ``rows`` 는 최근 날짜가 앞이다."""
    recent_rows = rows[:RECENT_WINDOW]
    baseline_rows = rows[RECENT_WINDOW : RECENT_WINDOW + BASELINE_WINDOW]
    recent_p95, recent_samples = _usable_days(recent_rows)
    baseline_p95, baseline_samples = _usable_days(baseline_rows)
    verdict = detect_regression(recent_p95, baseline_p95)
    return {
        "regressed": verdict.regressed,
        "sample_shift": bool(verdict.regressed) and detect_sample_shift(recent_rows, baseline_rows),
        "recent_p95": verdict.recent_p95,
        "baseline_p95": verdict.baseline_p95,
        "ratio": verdict.ratio,
        "recent_samples": recent_samples,
        "baseline_samples": baseline_samples,
    }, verdict


def _usable_days(rows: list[dict[str, Any]]) -> tuple[list[float | None], int]:
    """판정에 쓸 날짜별 p95 와, 판정에 쓰는 날의 표본을 더한 수."""
    p95s = [p95_for_regression(row["p95"], int(row["samples"])) for row in rows]
    return p95s, sum(int(row["samples"]) for row, p95 in zip(rows, p95s) if p95 is not None)


def _warning(metric: str, verdict: RegressionVerdict, sample_shift: bool) -> str:
    if sample_shift:
        return (
            f"{metric}: ⚠️ 표본 구성 변화 의심 — p95 x{verdict.ratio:.2f} 상승했으나 "
            f"p50 안정·표본 급감(모집단 이동). red 아님, 표본 회복 후 재평가."
        )
    return (
        f"{metric}: recent p95 {verdict.recent_p95:.0f}ms vs baseline 중앙값 "
        f"{verdict.baseline_p95:.0f}ms (x{verdict.ratio:.2f})"
    )
