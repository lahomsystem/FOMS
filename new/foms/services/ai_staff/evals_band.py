"""상담 AI 평가 — 흔들림 셈과 효과 판정(설계서 2026-12-14-ai-eval-noise-fixes 2.5). 순수 셈만 한다(DB · 화면 없음).

화면 구절(:func:`foms.services.ai_staff.evals_view._band_phrase`)과 읽기 전용 스크립트(``scripts/ops/ai_eval_compare.py``)가
이 모듈 하나의 셈을 같이 쓴다. 결과 줄의 ``case_marks``(차례 번호 글 → 통과 횟수) · ``repeats`` · ``judge`` · ``set_key`` ·
``excluded`` 칸만 읽는다(글 없음).

- **기준선**(:func:`baseline_of`): 새 결과와 같은 고정 지문(``set_key``) · 같은 판정 판 · 같은 되풀이 수로 끝까지 돈 지난 시험들.
  두 번 이상(:data:`MIN_BASE`)이어야 폭이 선다.
- **폭**: 문제마다 기준선의 통과 횟수 가장 적은 값~가장 많은 값. 새 횟수가 폭보다 높으면 '확실히 좋아짐', 낮으면 '확실히 나빠짐'.
- **빼기**: 결과 줄 ``excluded`` 에 든 번호는 새 결과 · 기준선 어느 쪽에 있어도 양쪽에서 뺀다. 남은 공통 문제만 센다.
- **덧붙임**: 문제별 다수결 수(되풀이의 절반 넘게 통과) · 총점(공통 문제의 통과 횟수 합)의 기준선 평균과 차이. 차이가
  :data:`NOISE_TOTAL` 안이면 흔들림 안.
- **하나 빼고 견주기**(:func:`leave_one_out`): 기준선 하나씩을 새 결과로 놓고 나머지와 견준다 — 아무것도 안 고쳤는데 저절로 나오는
  거짓 좋아짐 · 나빠짐 수.
"""

from __future__ import annotations

import statistics
from dataclasses import dataclass
from typing import Any, Iterable, Mapping, Optional, Sequence

__all__ = ["MIN_BASE", "NOISE_TOTAL", "Band", "baseline_of", "compare", "effect", "excluded_of", "leave_one_out", "marks_of",
           "phrase", "repeats_of", "wins"]

MIN_BASE = 2  # 폭을 세우려면 필요한 기준선 시험 수
NOISE_TOTAL = 4  # 총점 차이가 이 안(±)이면 흔들림 안(설계서 2.5 — 한 번 대 한 번 차이의 표준 편차 약 2.1)
_DONE = "done"  # evals.DONE 과 같은 글자 — 순수 셈 모듈이라 evals 를 가져오지 않는다


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def marks_of(run: Optional[Mapping[str, Any]]) -> Optional[dict[str, int]]:
    """결과 줄의 문제별 통과 횟수(``case_marks``) — 없으면 ``None``."""
    raw = run.get("case_marks") if run is not None else None
    if not isinstance(raw, dict):
        return None
    return {str(k): v for k, v in raw.items() if _is_int(v)}


def repeats_of(run: Optional[Mapping[str, Any]]) -> int:
    """푼 횟수(칸이 없으면 1)."""
    value = run.get("repeats") if run is not None else None
    return value if _is_int(value) and value > 0 else 1


def excluded_of(run: Optional[Mapping[str, Any]]) -> frozenset[str]:
    """그 시험에서 뺀 번호(``excluded`` — 칸이 없거나 꼴이 틀리면 빈 목록)."""
    raw = run.get("excluded") if run is not None else None
    if not isinstance(raw, (list, tuple)):
        return frozenset()
    return frozenset(str(n) for n in raw if _is_int(n) or (isinstance(n, str) and n.isdigit()))


def _judge_of(run: Mapping[str, Any]) -> int:
    value = run.get("judge")
    return value if _is_int(value) else 1  # 칸 없는 옛 줄은 1 판(evals_view._judge_of 와 같다)


def wins(count: int, times: int) -> bool:
    """문제별 다수결 — 푼 횟수의 절반 넘게 통과(세 번 중 두 번 이상)."""
    return count * 2 > times


def baseline_of(new: Mapping[str, Any], history: Iterable[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    """``history``(지난 시험들)에서 기준선이 될 것만 — 같은 고정 지문 · 판정 판 · 되풀이 수로 끝까지 돈 것, 새 결과 자신은 뺀다."""
    key = new.get("set_key")
    if not key:
        return []
    return [run for run in history
            if run.get("id") != new.get("id") and run.get("status") == _DONE and run.get("set_key") == key
            and _judge_of(run) == _judge_of(new) and repeats_of(run) == repeats_of(new) and marks_of(run) is not None]


@dataclass(frozen=True)
class Band:
    """새 결과 하나를 기준선과 견준 결과 — 차례 번호는 글로 담는다(``common`` 은 센 문제 수)."""

    base_runs: int  # 기준선 시험 수
    common: int  # 센 문제 수(뺀 문제 제외)
    better: tuple[str, ...]  # 확실히 좋아진 문제
    worse: tuple[str, ...]  # 확실히 나빠진 문제
    dropped: tuple[str, ...]  # 뺀 번호(새 결과 · 기준선 어디서든)
    total_new: int  # 새 결과 총점(센 문제의 통과 횟수 합)
    total_base: float  # 기준선 총점 평균
    base_sd: float  # 기준선 총점의 표준 편차(표본)
    majority_new: int  # 새 결과의 다수결 문제 수
    majority_base: tuple[int, ...]  # 기준선 시험마다의 다수결 문제 수

    @property
    def diff(self) -> float:
        """총점 차이(새 결과 − 기준선 평균, 소수 한 자리)."""
        return round(self.total_new - self.total_base, 1)

    @property
    def within_noise(self) -> bool:
        """총점 차이가 흔들림 안(±:data:`NOISE_TOTAL`)인가."""
        return abs(self.diff) <= NOISE_TOTAL


def compare(new: Mapping[str, Any], base: Sequence[Mapping[str, Any]]) -> Optional[Band]:
    """새 결과를 기준선(:func:`baseline_of` 가 거른 것)과 폭으로 견준다. 기준선이 :data:`MIN_BASE` 번 미만이거나 통과 횟수 칸이
    없는 시험이 끼면 ``None``."""
    now = marks_of(new)
    tables = [marks_of(run) for run in base]
    if now is None or len(base) < MIN_BASE or any(table is None for table in tables):
        return None
    tables = [table for table in tables if table is not None]
    dropped = excluded_of(new).union(*(excluded_of(run) for run in base))
    common = sorted(set(now).intersection(*tables) - dropped, key=lambda turn: (len(turn), turn))
    better = tuple(t for t in common if now[t] > max(table[t] for table in tables))
    worse = tuple(t for t in common if now[t] < min(table[t] for table in tables))
    totals = [sum(table[t] for t in common) for table in tables]
    times = repeats_of(new)
    return Band(
        base_runs=len(base), common=len(common), better=better, worse=worse,
        dropped=tuple(sorted(dropped, key=lambda turn: (len(turn), turn))),
        total_new=sum(now[t] for t in common), total_base=sum(totals) / len(totals), base_sd=statistics.stdev(totals),
        majority_new=sum(wins(now[t], times) for t in common),
        majority_base=tuple(sum(wins(table[t], repeats_of(run)) for t in common) for run, table in zip(base, tables)))


def effect(band: Band, threshold: int) -> bool:
    """효과 있음 — (확실히 좋아짐 − 확실히 나빠짐)이 ``threshold`` 이상이고 나빠짐이 1 이하(문턱은 설계서 8절 시험으로 정한다)."""
    return len(band.better) - len(band.worse) >= threshold and len(band.worse) <= 1


def leave_one_out(base: Sequence[Mapping[str, Any]]) -> list[tuple[Any, Optional[Band]]]:
    """기준선 시험 하나씩을 새 결과로 놓고 나머지와 견준다 — (시험 번호, 견준 결과). 나머지가 두 번 미만이면 결과가 ``None``."""
    return [(run.get("id"), compare(run, [other for other in base if other is not run])) for run in base]


def phrase(band: Band) -> str:
    """화면 구절 — "같은 문제로 본 지난 시험 N번과 견주면 늘 보던 폭을 넘어 좋아진 문제 n개 · 나빠진 문제 m개"(뺀 문제가 있으면
    ". 뺀 문제 k개"를 붙인다)."""
    text = (f"같은 문제로 본 지난 시험 {band.base_runs}번과 견주면 늘 보던 폭을 넘어 "
            f"좋아진 문제 {len(band.better)}개 · 나빠진 문제 {len(band.worse)}개")
    return text + (f". 뺀 문제 {len(band.dropped)}개" if band.dropped else "")
