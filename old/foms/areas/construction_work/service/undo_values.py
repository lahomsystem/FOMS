"""취소 기록과 견줄 주문 문서의 칸을 읽고, 앞 값으로 되돌린다."""

import copy
from typing import Any, Optional

from foms.areas.construction_work.schemas.undo import PATHS
from foms.services.orders.remake_state import open_cycle as open_remake


def read_value(sd: Any, path: tuple) -> list:
    """칸이 있는지와 그 값의 사본. ``[있나, 값]``."""
    node = sd
    for key in path:
        if not isinstance(node, dict) or key not in node:
            return [False, None]
        node = node[key]
    return [True, copy.deepcopy(node)]


def write_value(sd: dict, path: tuple, state: list) -> None:
    """`read_value` 가 준 모습대로 칸을 되돌린다. 없던 칸이면 지운다."""
    node = sd
    for key in path[:-1]:
        child = node.get(key)
        if not isinstance(child, dict):
            if not state[0]:
                return
            child = node[key] = {}
        node = child
    if state[0]:
        node[path[-1]] = copy.deepcopy(state[1])
    else:
        node.pop(path[-1], None)


def snapshot(sd: Any) -> dict[str, list]:
    """취소하면 되돌릴 칸의 지금 값."""
    return {".".join(path): read_value(sd, path) for path in PATHS}


def doc_of(order: Any) -> dict:
    """주문 문서. 비었거나 모양이 다르면 빈 문서."""
    value = getattr(order, "structured_data", None)
    return value if isinstance(value, dict) else {}


def as_cycle_count(sd: dict) -> int:
    """주문에 남아 있는 AS 건수."""
    lifecycle = sd.get("as_lifecycle")
    cycles = lifecycle.get("cycles") if isinstance(lifecycle, dict) else None
    return len(cycles) if isinstance(cycles, list) else 0


def remake_id(sd: dict) -> Optional[str]:
    """지금 열려 있는 재시공 건의 번호(없으면 None)."""
    cycle = open_remake(sd)
    return str(cycle.get("cycle_id")) if cycle else None


def has_evidence(sd: dict) -> bool:
    """시공 사진이나 서명을 하나라도 올렸는가."""
    evidence = read_value(sd, ("construction", "evidence"))[1]
    return isinstance(evidence, dict) and bool(
        evidence.get("before") or evidence.get("after") or evidence.get("signature_att_id"))
