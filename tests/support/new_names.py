"""옛 코드와 새 코드에서 이름이 다른 함수를 옛 이름 하나로 찾는다.

새 코드는 다른 파일이 부르는 이름에 밑줄을 붙이지 않는다. 그래서 옛 파일의 ``_actor`` 가 새 파일에서는 ``actor`` 다.
"""
from __future__ import annotations

from types import ModuleType
from typing import Any


def name_in(module: ModuleType, old_name: str) -> str:
    """이 파일에서 쓰는 이름. 옛 이름도 밑줄을 뗀 이름도 없으면 옛 이름을 그대로 준다."""
    bare = old_name.lstrip("_")
    return bare if not hasattr(module, old_name) and hasattr(module, bare) else old_name


def find(module: ModuleType, old_name: str) -> Any:
    """옛 이름으로 함수나 상수를 꺼낸다."""
    return getattr(module, name_in(module, old_name))
