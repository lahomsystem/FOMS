"""설치 시공비 — 운임 셈(설계서 ``docs/specs/2026-12-09-installer-pay_SPEC.md`` §4 · §5.1.4).

규칙: 거리는 km 로 반올림(사사오입)한다. 80km 미만은 0원, 80km 이상은 3만 원에 80km 를 넘은 몫의 온전한 10km 마다 1만 원을
더하고, 남은 거리가 6km 이상이면 1만 원을 더 붙인다. 위 한도는 없다(정본 §2 "10km마다 계속 1만 원 더하기").

다섯 숫자(80 · 3만 · 10 · 1만 · 6)는 코드에 박지 않고 설정의 운임 규칙(``price_versions[].freight``, §5.2.2)에서 받는다.
여기 :data:`DEFAULT_FREIGHT` 는 설정이 비었을 때 쓰는 처음 값이다. 순수 함수만 둔다(DB · Flask 없음).
"""
from __future__ import annotations

from typing import Any, Mapping, Optional

__all__ = ["DEFAULT_FREIGHT", "freight_for_km", "freight_for_meters", "km_from_meters", "normalize_freight_rule"]

#: 운임 규칙 처음 값(정본 §4). 열쇠 이름은 설정 모양(§5.2.2)과 같다.
DEFAULT_FREIGHT: dict[str, int] = {
    "free_km": 80,      # 이 거리보다 짧으면 0원
    "base": 30_000,     # 이 거리부터 드리는 기본 운임
    "step_km": 10,      # 넘은 거리를 이 km 마다 끊어
    "step_pay": 10_000,  # 한 칸마다 더하는 돈
    "round_up_km": 6,   # 남은 거리가 이 km 이상이면 한 칸 더
}


def km_from_meters(meters: Any) -> int:
    """미터를 km 로 반올림한다(사사오입 — 85,500m 는 86km, 84,500m 는 85km).

    파이썬 ``round()`` 는 5를 짝수 쪽으로 보내서 쓰지 않는다. 정수 셈이라 두 번 반올림도 없다.
    """
    m = int(meters)
    if m < 0:
        raise ValueError("거리는 0 보다 작을 수 없습니다")
    return (m + 500) // 1000


def _whole_number(value: Any) -> int:
    """운임 규칙 한 칸을 정수로 바꾼다. 숫자가 아니면 화면에 보일 글로 거절한다."""
    try:
        return int(value)
    except (TypeError, ValueError):
        raise ValueError("운임 규칙 값은 숫자로 넣어 주세요") from None


def normalize_freight_rule(rule: Optional[Mapping[str, Any]]) -> dict[str, int]:
    """운임 규칙을 정수 다섯 칸으로 맞춘다. 빠진 칸은 처음 값으로 채운다."""
    out = dict(DEFAULT_FREIGHT)
    for key in DEFAULT_FREIGHT:
        if isinstance(rule, Mapping) and rule.get(key) is not None:
            out[key] = _whole_number(rule[key])
    if out["step_km"] <= 0:
        raise ValueError("운임 규칙의 끊는 거리(step_km)는 1 이상이어야 합니다")
    return out


def freight_for_km(km: int, rule: Optional[Mapping[str, Any]] = None) -> int:
    """반올림한 km 하나의 운임(원)."""
    r = normalize_freight_rule(rule)
    km = int(km)
    if km < r["free_km"]:
        return 0
    over = km - r["free_km"]
    steps, rest = divmod(over, r["step_km"])
    extra = r["step_pay"] if rest >= r["round_up_km"] else 0
    return r["base"] + steps * r["step_pay"] + extra


def freight_for_meters(meters: Any, rule: Optional[Mapping[str, Any]] = None) -> tuple[int, int]:
    """미터 거리 → ``(반올림한 km, 운임 원)``."""
    km = km_from_meters(meters)
    return km, freight_for_km(km, rule)
