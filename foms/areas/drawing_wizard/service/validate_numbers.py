"""마법사 검사들이 함께 쓰는 숫자 검사."""


def _is_number(value) -> bool:
    """bool이 아닌 int/float이면 True."""
    return not isinstance(value, bool) and isinstance(value, (int, float))


def _is_number_in_range(value, low: float, high: float) -> bool:
    """value가 숫자이고 [low, high] 범위에 있으면 True."""
    return _is_number(value) and low <= value <= high
