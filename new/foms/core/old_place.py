"""문이 옛 함수를 부르는 법."""

from __future__ import annotations

from collections.abc import Callable
from functools import wraps
from types import ModuleType

__all__ = ["look_up_each_time"]


def look_up_each_time[**P, R](module: ModuleType, function: Callable[P, R]) -> Callable[P, R]:
    """부를 때마다 옛 모듈에서 함수를 다시 찾는다. 시험이 옛 자리를 가짜로 바꿔 끼우면 이 문으로도 진짜가 돌지 않는다."""
    name = function.__name__

    @wraps(function)
    def call(*args: P.args, **kwargs: P.kwargs) -> R:
        return getattr(module, name)(*args, **kwargs)

    return call
