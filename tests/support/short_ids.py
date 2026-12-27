"""값마다 다른 시험에 붙일 짧은 이름. 값이 길면 시험 이름도 길어져 윈도우에서 오류가 난다."""
from __future__ import annotations

from typing import Any

_LONGEST = 12


def short(value: Any) -> str:
    """값을 글로 적은 것의 앞부분. 같은 이름이 둘이면 pytest 가 번호를 붙여 가른다."""
    return str(value)[:_LONGEST]
