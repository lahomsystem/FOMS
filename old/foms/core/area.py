"""옛 함수 맨 위에 거는 문. 주소가 아니라 함수 하나를 새 코드로 갈아 끼울 때 쓴다::

    if uses_new("order_rules"):
        return new_module.save(order)

요청 안에서는 스위치 화면에서 정한 대로 가고, 워커 · 밤 작업 · 명령에서는 '모두 새 코드'일 때만 새 코드로 간다.
한 작업은 끝까지 한쪽으로만 간다. 어디까지가 한 작업인지는 :mod:`foms.platform.area_job` 에 적었다.
"""

from __future__ import annotations

from foms.platform.area_job import one_job
from foms.platform.area_switch import new_areas_mark, uses_new

__all__ = ["new_areas_mark", "one_job", "uses_new"]
