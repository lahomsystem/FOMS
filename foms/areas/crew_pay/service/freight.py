"""거리에 맞는 운임을 셈한다."""

from __future__ import annotations

from typing import Any, Mapping, Optional

__all__ = ["DEFAULT_FREIGHT", "freight_for_km", "freight_for_meters", "km_from_meters", "normalize_freight_rule"]

#: 운임 규칙 처음 값. 열쇠 이름은 저장한 설정과 같다.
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
