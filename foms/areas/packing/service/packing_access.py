"""남의 공장 줄을 체크하려 할 때의 거절."""

from __future__ import annotations

from foms.areas.production_base.service.factory_constants import factory_label

#: 거절 코드. 화면이 이 이름으로 가려낸다.
FACTORY_FORBIDDEN_CODE = "PACKING_FACTORY_FORBIDDEN"


def factory_forbidden_message(factory: int, mine: tuple[int, ...]) -> str:
    """어느 공장에서 체크하는 줄인지 알려 주는 글."""
    label = factory_label(factory)
    if len(mine) == 1:
        return f"{label} 줄은 {label}에서 체크해요. 내 공장({factory_label(mine[0])}) 줄만 체크할 수 있어요."
    return f"{label} 줄은 체크할 수 없어요."
