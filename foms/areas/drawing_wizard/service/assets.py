"""도면 마법사의 규칙."""

from foms.areas.drawing_base.service.key_safety import split_deletable_keys


def _deletable_after(db, order_id: int, sd_after: dict, keys) -> list:
    """커밋 뒤 지울 후보 중 "지워도 되는 key"만(공통 판정 drawing_key_safety, 스코프 drawing)."""
    cands = [k for k in (keys or []) if isinstance(k, str) and k]
    if not cands:
        return []
    deletable, _retained = split_deletable_keys(db, order_id, sd_after, cands, scope='drawing')
    return [k for k in cands if k in deletable]
