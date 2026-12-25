"""사람이 채점한 결과와 견주어 채점하는 AI가 얼마나 맞는지 재고, 시험 통과율을 바로잡는다.

DB와 네트워크를 쓰지 않는 순수 셈이고, 표준 라이브러리만 쓴다.

- 두 비율: `caught` 는 사람이 '안 돼요'라고 한 답을 AI도 실패로 본 비율, `passed_ok` 는 사람이 '보내도 돼요'라고 한 답을
  AI도 통과로 본 비율이다.
- 바로잡은 통과율: 두 비율로 AI가 잘못 본 몫을 덜어 낸 값이다(`rogan_gladen`). 두 비율의 합이 1 이하면 채점이 동전
  던지기보다 나을 것이 없으므로 값을 내지 않는다.
- 오차 폭: 세 비율을 `ROUNDS` 번 다시 뽑아 구한 95% 범위다. 씨앗(`SEED`)이 정해져 있어 재료가 같으면 값도 늘 같다.
- 보이는 때: 채점한 초안이 `MIN_GRADED` 개 이상이고 '보내도 돼요'와 '안 돼요'가 각각 `MIN_EACH` 개 이상일 때만 비율을
  낸다. 그 전에는 채점한 수만 채운다.
"""

from __future__ import annotations

import bisect
import math
import random
from dataclasses import dataclass
from typing import Optional, Sequence

__all__ = ["MIN_EACH", "MIN_GRADED", "ROUNDS", "SEED", "Calibration", "binomial_cdf", "bootstrap_range", "calibrate",
           "quantile", "rogan_gladen", "wilson_range"]
MIN_GRADED, MIN_EACH = 30, 5
ROUNDS, SEED = 2000, 20261123
LOW, HIGH = 0.025, 0.975


@dataclass(frozen=True)
class Calibration:
    """채점 견주기 결과 — 채점한 초안 수 · 사람이 '보내도 돼요' · '안 돼요'로 채점한 수 · 두 비율 · 바로잡은 통과율 · 오차 폭(없으면 ``None``)."""

    graded: int
    ok: int
    bad: int
    caught: Optional[float] = None
    passed_ok: Optional[float] = None
    corrected: Optional[float] = None
    low: Optional[float] = None
    high: Optional[float] = None
    observed: Optional[float] = None

    @property
    def ready(self) -> bool:
        """비율을 낼 만큼 모였나(모듈 설명 '보이는 때')."""
        return self.graded >= MIN_GRADED and self.ok >= MIN_EACH and self.bad >= MIN_EACH


def rogan_gladen(observed: float, sensitivity: float, specificity: float) -> Optional[float]:
    """바로잡은 통과율 — ``(observed + specificity − 1) / (sensitivity + specificity − 1)`` 을 0 ~ 1 로. 분모 ≤ 0 이면 ``None``."""
    denominator = sensitivity + specificity - 1
    if denominator <= 0:
        return None
    return min(1.0, max(0.0, (observed + specificity - 1) / denominator))


def binomial_cdf(n: int, p: float) -> list[float]:
    """이항 분포(시행 ``n`` · 확률 ``p``)의 누적 확률 표 — 길이 ``n + 1``, 마지막은 1. 로그 감마로 세어 큰 ``n`` 도 넘치지 않는다."""
    if p <= 0:
        return [1.0] * (n + 1)
    if p >= 1:
        return [0.0] * n + [1.0]
    log_p, log_q = math.log(p), math.log1p(-p)
    total, table = 0.0, []
    for k in range(n + 1):
        log_c = math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)
        total += math.exp(log_c + k * log_p + (n - k) * log_q)
        table.append(total)
    table[-1] = 1.0
    return table


def _draw(rng: random.Random, table: Sequence[float]) -> int:
    """누적 확률 표에서 하나 뽑기(이분 찾기)."""
    return min(bisect.bisect_right(table, rng.random()), len(table) - 1)


def quantile(sorted_values: Sequence[float], q: float) -> float:
    """정렬된 값의 ``q`` 백분위수(선형 보간 — 값이 하나면 그 값)."""
    position = q * (len(sorted_values) - 1)
    low = int(math.floor(position))
    high = min(low + 1, len(sorted_values) - 1)
    return sorted_values[low] + (sorted_values[high] - sorted_values[low]) * (position - low)


def bootstrap_range(observed: tuple[int, int], ok: tuple[int, int], bad: tuple[int, int], *, rounds: int = ROUNDS,
                    seed: int = SEED) -> Optional[tuple[float, float]]:
    """바로잡은 통과율의 오차 폭(2.5 · 97.5 백분위수). 짝은 (모두, 그 가운데 수) — 본 통과 · 사람이 '보내도 돼요'라고 한 것에서 AI 통과 ·
    사람이 '안 돼요'라고 한 것에서 AI 실패. 정해지는 판(분모 > 0)이 하나도 없으면 ``None``."""
    tables = [(n, binomial_cdf(n, hit / n)) for n, hit in (observed, ok, bad)]
    rng = random.Random(seed)
    values = []
    for _ in range(rounds):
        p, se, sp = (_draw(rng, table) / n for n, table in tables)
        value = rogan_gladen(p, se, sp)
        if value is not None:
            values.append(value)
    if not values:
        return None
    values.sort()
    return quantile(values, LOW), quantile(values, HIGH)


def calibrate(pairs: Sequence[tuple[bool, bool]], observed: tuple[int, int] = (0, 0)) -> Calibration:
    """채점 짝(사람이 '보내도 돼요'라고 했는가, AI 통과인가) · 보이는 시험의 (판정받은 초안 수, 통과 수) → :class:`Calibration`.

    모이기 전(:attr:`Calibration.ready` 거짓)에는 수만 채운다. 판정받은 초안이 없으면(옛 자로 돈 시험 등) 두 비율만 낸다.
    """
    ok = sum(1 for owner_ok, _judge in pairs if owner_ok)
    bad = len(pairs) - ok
    counts = Calibration(graded=len(pairs), ok=ok, bad=bad)
    if not counts.ready:
        return counts
    ok_pass = sum(1 for owner_ok, judge_pass in pairs if owner_ok and judge_pass)
    bad_fail = sum(1 for owner_ok, judge_pass in pairs if not owner_ok and not judge_pass)
    sensitivity, specificity = ok_pass / ok, bad_fail / bad
    total, passed = observed
    if total <= 0:
        return Calibration(len(pairs), ok, bad, caught=specificity, passed_ok=sensitivity)
    rate = passed / total
    corrected = rogan_gladen(rate, sensitivity, specificity)
    spread = bootstrap_range((total, passed), (ok, ok_pass), (bad, bad_fail)) if corrected is not None else None
    return Calibration(len(pairs), ok, bad, caught=specificity, passed_ok=sensitivity, corrected=corrected,
                       low=spread[0] if spread else None, high=spread[1] if spread else None, observed=rate)


def wilson_range(passed: int, total: int, z: float = 1.96) -> Optional[tuple[int, int]]:
    """통과율의 95% 범위(윌슨 구간, % 정수 · 0 ~ 100 으로 자름) — 표본이 작아도 0 아래 · 100 위로 나가지 않는다. 분모 0 이면 ``None``."""
    if total <= 0:
        return None
    share, z2 = passed / total, z * z
    middle = (share + z2 / (2 * total)) / (1 + z2 / total)
    half = z * math.sqrt(share * (1 - share) / total + z2 / (4 * total * total)) / (1 + z2 / total)
    return max(0, round((middle - half) * 100)), min(100, round((middle + half) * 100))
