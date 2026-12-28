"""열려 있는 도면 카드 화면에 알려 줄, 주문마다의 막힘을 계산하고 캐시에 둔다."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any, Callable, Optional

from foms.areas.production_base.service.part_card_state import BLOCK_HOLD, order_block
from foms.areas.production_base.service.part_mark_write import NOT_IN_PRODUCTION_MESSAGE
from foms.areas.production_base.service.production_home_read_model import (
    production_home_stage,
)
from foms.core.memo import TimedMemo
from foms.services.drawing_confirm_cleanup import resolve_final_drawing_files
from foms.services.orders.drawing_fix import blocked
from foms.services.orders.state_axes import read_main_stage

#: 생산 단계가 아닌 주문의 막힘 코드. 카드 쓰기를 거절할 때와 같고, 화면은 이 코드를 받으면 모든 칸을 막는다.
NOT_IN_PRODUCTION = "NOT_IN_PRODUCTION"

#: 막힘 칸의 색을 정하는 값. 시공 단계(제작 완료)는 완료 색이고 다른 단계는 보류 색이다.
_DONE_KIND = "done"
_PRODUCTION = "PRODUCTION"
_CONSTRUCTION = "CONSTRUCTION"

#: 제작 완료된 주문의 카드를 눌렀을 때 나오는 글.
DONE_WHY = "제작 완료된 주문이에요. 되돌리려면 작업 시트에서 [완료 취소]를 눌러 주세요."


def stage_block(stage: Optional[str]) -> dict[str, str]:
    """생산 단계가 아닌 주문의 카드에 보일 막힘 칸. ``text`` 는 첫 화면의 단계 글이다(시공 단계는 "제작 완료").

    카드를 누르면 나오는 글 ``why`` 는 시공 단계면 :data:`DONE_WHY`, 다른 단계면 카드 쓰기를 거절하는 글과 같다.
    """
    done = stage == _CONSTRUCTION
    return {"kind": _DONE_KIND if done else BLOCK_HOLD, "text": production_home_stage(stage, True, [], False)[0],
            "why": DONE_WHY if done else NOT_IN_PRODUCTION_MESSAGE, "code": NOT_IN_PRODUCTION}


#: 제작 완료 칸. 화면 설정에 미리 실어 두면, 제작 완료에 성공했을 때 화면이 서버에 다시 묻지 않고 카드에 그린다.
DONE_BLOCK = stage_block(_CONSTRUCTION)


def _hold_on(sd: dict[str, Any]) -> bool:
    production = sd.get("production") if isinstance(sd.get("production"), dict) else {}
    hold = production.get("hold") if isinstance(production.get("hold"), dict) else {}
    return bool(hold.get("active"))


def drawing_keys(sd: Any) -> list[str]:
    """지금 확정 도면의 key 목록(저장된 순서). 화면은 이 값을 견주어 카드를 다시 그릴지 정한다."""
    return [str(entry["key"]) for entry in resolve_final_drawing_files(sd)]


def order_sync_block(sd: Any, status: Any = None, flat_stage: Any = None, *, lead: bool = False) -> dict[str, Any]:
    """주문 하나의 지금 막힘 ``{all, keys, dkeys}``.

    ``all`` 은 주문 전체의 막힘 칸이고 없으면 None 이다. ``keys`` 는 따로 막힌 도면의 ``{도면 key: 칸}``, ``dkeys`` 는 지금 확정 도면의
    key 목록이다. ``dkeys`` 는 어느 단계에서나 준다.

    Args:
        sd: 주문의 ``structured_data``.
        status: 주문의 ``status``. 단계를 읽을 때 함께 본다.
        flat_stage: 주문의 ``erp_stage_code``. 단계를 읽지 못한 주문의 칸 글에만 쓴다.
        lead: 보는 사람이 보류를 풀 수 있는지. 보류 까닭 글만 달라진다.
    """
    sd = sd if isinstance(sd, dict) else {}
    stage = read_main_stage(SimpleNamespace(structured_data=sd, status=status, is_erp_order=True))
    dkeys = drawing_keys(sd)
    if stage != _PRODUCTION:
        return {"all": stage_block(stage or flat_stage), "keys": {}, "dkeys": dkeys}
    row = {"hold_active": _hold_on(sd), "structured_data": sd}
    whole = order_block(row, lead=lead)
    if whole is not None:
        return {"all": whole, "keys": {}, "dkeys": dkeys}
    fix = blocked(sd)
    keys = {}
    for entry in resolve_final_drawing_files(sd):
        block = order_block(row, entry, fix=fix, lead=lead)
        if block is not None:
            keys[entry["key"]] = block
    return {"all": None, "keys": keys, "dkeys": dkeys}


#: 캐시에 두는 최대 개수. 넘치면 가장 오래 쓰지 않은 것부터 버린다. 하나가 1KB 안쪽이라 모두 2MB 를 넘지 않는다.
CACHE_SIZE = 2000

#: 캐시를 믿는 시간(초). 주문 버전을 올리지 않는 쓰기가 있어도 이 시간이 지나면 다시 읽는다.
CACHE_TTL_SECONDS = 300.0
_memo = TimedMemo(CACHE_TTL_SECONDS, CACHE_SIZE)


def _key(order_id: Any, head: tuple[Any, Any, Any], lead: bool = False) -> tuple[Any, ...]:
    version, status, flat_stage = head
    return int(order_id), int(version or 0), status, flat_stage, bool(lead)


def cached_blocks(heads: dict[int, tuple[Any, Any, Any]],
                  load: Callable[[list[int]], dict[int, Any]], *, lead: bool = False) -> dict[str, dict[str, Any]]:
    """주문마다의 지금 막힘 ``{주문 id 글: {all, keys, dkeys}}``. 캐시에 없는 주문만 읽어서 계산한다.

    Args:
        heads: 주문 id → (``mutation_version``, ``status``, ``erp_stage_code``). 이 값이 바뀌면 다시 계산한다.
        load: 주문 id 목록을 받아 ``{주문 id: structured_data}`` 를 주는 함수. 모두 캐시에 있으면 부르지 않는다.
        lead: 보는 사람이 보류를 풀 수 있는지. 글이 달라지므로 캐시도 따로 둔다.
    """
    out: dict[str, dict[str, Any]] = {}
    missing: list[int] = []
    for oid, head in heads.items():
        hit = _memo.get(_key(oid, head, lead))
        if hit is not None:
            out[str(oid)] = hit
        else:
            missing.append(int(oid))
    if not missing:
        return out
    sds = load(missing)
    for oid in missing:
        block = order_sync_block(sds.get(oid), heads[oid][1], heads[oid][2], lead=lead)
        _memo.put(_key(oid, heads[oid], lead), block)
        out[str(oid)] = block
    return out
