"""옛 도면 코드의 밑줄 이름을 새 코드에서 무엇이라 부르는지 찾아 준다.

새 코드는 다른 파일이 부르는 함수의 이름에서 밑줄을 뗐다. 옛것과 새것을 같은 시험으로 견주려면 두 이름을 함께 알아야 한다.
"""
from __future__ import annotations

from typing import Any

#: 밑줄만 뗀 것이 아니라 새로 지은 이름. 적지 않은 것은 밑줄만 뗐다.
_RENAMED = {
    "_table": "factory_table", "_items": "asked_items", "_notes": "load_notes", "_orders": "load_orders",
}


def found_names(code: Any, old_name: str) -> list[str]:
    """모듈 ``code`` 에 있는 이름만 준다. 옛 이름이 먼저이고, 하나도 없으면 빈 목록이다."""
    names = dict.fromkeys((old_name, _RENAMED.get(old_name, ""), old_name.lstrip("_")))
    return [name for name in names if name and hasattr(code, name)][:1]


def name_in(code: Any, old_name: str) -> str:
    """모듈 ``code`` 에서 옛 이름 ``old_name`` 인 것의 지금 이름을 준다.

    Raises:
        AttributeError: 옛 이름도 새 이름도 없다.
    """
    for name in found_names(code, old_name):
        return name
    raise AttributeError(f"{code.__name__} 에 {old_name} 이(가) 없습니다")


def in_code(code: Any, old_name: str) -> Any:
    """모듈 ``code`` 에서 옛 이름 ``old_name`` 인 함수나 값을 준다."""
    return getattr(code, name_in(code, old_name))
