"""packing_access.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

from foms.areas.production_base.service.factory_constants import factory_label

#: 남의 공장 줄 체크 거절(403).
FACTORY_FORBIDDEN_CODE = "PACKING_FACTORY_FORBIDDEN"


def factory_forbidden_message(factory: int, mine: tuple[int, ...]) -> str:
    """남의 공장 줄을 체크하려 할 때의 글 — "1공장 줄은 1공장에서 체크해요. 내 공장(2공장) 줄만 체크할 수 있어요."."""
    label = factory_label(factory)
    if len(mine) == 1:
        return f"{label} 줄은 {label}에서 체크해요. 내 공장({factory_label(mine[0])}) 줄만 체크할 수 있어요."
    return f"{label} 줄은 체크할 수 없어요."
