"""sync_blocks.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

import threading
import time
from collections import OrderedDict
from types import SimpleNamespace
from typing import Any, Callable, Iterable, Optional

from foms.areas.production_base.service.part_card_state import BLOCK_HOLD, order_block
from foms.areas.production_base.service.part_mark_write import NOT_IN_PRODUCTION_MESSAGE
from foms.areas.production_base.service.production_home_read_model import production_home_stage
from foms.services.drawing_confirm_cleanup import resolve_final_drawing_files
from foms.services.orders.drawing_fix import blocked
from foms.services.orders.state_axes import read_main_stage

#: 생산 단계가 아닌 주문의 막힘 코드 — 카드 쓰기 거절과 같은 코드(판 JS 는 이 코드면 모든 칸을 막는다).
NOT_IN_PRODUCTION = "NOT_IN_PRODUCTION"

#: 시공 단계(제작 완료) 칸은 완료 칸 색(``pp-st-done``), 그 밖 단계는 보류 칸 색.
_DONE_KIND = "done"
_PRODUCTION = "PRODUCTION"
_CONSTRUCTION = "CONSTRUCTION"

#: 제작 완료 칸을 눌렀을 때 글(사장님 2026-11-26).
DONE_WHY = "제작 완료된 주문이에요. 되돌리려면 작업 시트에서 [완료 취소]를 눌러 주세요."


def stage_block(stage: Optional[str]) -> dict[str, str]:
    """생산 단계가 아닌 주문의 카드 칸 — 글 = 첫 화면 단계 글(시공 단계 = "제작 완료").

    까닭 글: 시공 단계(제작 완료) = :data:`DONE_WHY`(사장님 2026-11-26 — 방금 완료한 사람에게 "생산 단계 주문이 아니에요"는 어색),
    그 밖 단계 = 카드 쓰기 거절 글 그대로. 서버 거절(409) 글은 안 바꾼다.
    """
    done = stage == _CONSTRUCTION
    return {"kind": _DONE_KIND if done else BLOCK_HOLD, "text": production_home_stage(stage, True, [], False)[0],
            "why": DONE_WHY if done else NOT_IN_PRODUCTION_MESSAGE, "code": NOT_IN_PRODUCTION}


#: 제작 완료(시공 단계) 칸 — 판 설정에 실어 제작 완료 성공 응답 때 판 JS 가 그 주문 카드에 그린다(C09).
DONE_BLOCK = stage_block(_CONSTRUCTION)


def _hold_on(sd: dict[str, Any]) -> bool:
    production = sd.get("production") if isinstance(sd.get("production"), dict) else {}
    hold = production.get("hold") if isinstance(production.get("hold"), dict) else {}
    return bool(hold.get("active"))


def drawing_keys(sd: Any) -> list[str]:
    """주문의 지금 확정 도면 key 목록(저장 순서) — 카드 key 와 같은 값. 판이 카드를 바꿔 끼울지 가리는 재료(``dkeys``)."""
    return [str(entry["key"]) for entry in resolve_final_drawing_files(sd)]


def order_sync_block(sd: Any, status: Any = None, flat_stage: Any = None, *, lead: bool = False) -> dict[str, Any]:
    """주문 하나의 지금 막힘 ``{all, keys, dkeys}`` — ``all`` = 주문 통째 칸(없으면 None), ``keys`` = 그 장만 막힌 장 key → 칸,
    ``dkeys`` = 지금 확정 도면 key 목록(생산 · 시공 단계 모두 — 생산 중 도면이 바뀌면 열려 있는 판이 카드를 바꿔 끼운다).

    Args:
        sd: 주문 ``structured_data``.
        status: 주문 ``status``(단계 판정의 옛 값 — ``read_main_stage``).
        flat_stage: 주문 ``erp_stage_code``(단계를 못 읽는 옛 주문의 칸 글에만).
        lead: 보는 사람이 보류를 풀 수 있는지(보류 까닭 글만 가른다 — 판이 그릴 때와 같은 ``order_block``).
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


#: 캐시 칸 수(LRU — 넘치면 가장 오래 안 쓴 것부터 버린다). 주문 한 칸이 1KB 안쪽이라 2,000칸 ≈ 2MB 안.
CACHE_SIZE = 2000

#: 캐시 수명(초) — 버전을 안 올리는 쓰기 길이 있어도 이 안에 맞춰진다.
CACHE_TTL_SECONDS = 300.0
_cache: "OrderedDict[tuple[Any, ...], tuple[dict[str, Any], float]]" = OrderedDict()
_lock = threading.Lock()
_clock = time.monotonic  # 시험이 바꿔 끼운다(수명 지남)


def _key(order_id: Any, head: tuple[Any, Any, Any], lead: bool = False) -> tuple[Any, ...]:
    version, status, flat_stage = head
    return int(order_id), int(version or 0), status, flat_stage, bool(lead)


def cached_blocks(heads: dict[int, tuple[Any, Any, Any]],
                  load: Callable[[list[int]], dict[int, Any]], *, lead: bool = False) -> dict[str, dict[str, Any]]:
    """주문마다 지금 막힘 — 캐시에 있으면 그것, 없거나 수명이 지났으면 그 주문들만 ``load`` 로 주문 JSON 을 읽어 계산해 넣는다.

    Args:
        heads: 주문 id → (``mutation_version``, ``status``, ``erp_stage_code``) — 받아 오기 쿼리가 이미 읽은 값.
        load: 주문 id 목록 → ``{주문 id: structured_data}``(부르는 쪽의 쿼리 한 번 — 캐시가 다 맞으면 부르지 않는다).
        lead: 보는 사람이 보류를 풀 수 있는지(답 193 — 캐시 열쇠에 든다, 반장 · 관리자 칸과 직원 칸이 따로).

    Returns:
        ``{주문 id 글: {all, keys, dkeys}}``(:func:`order_sync_block` 값).
    """
    now = _clock()
    out: dict[str, dict[str, Any]] = {}
    missing: list[int] = []
    with _lock:
        for oid, head in heads.items():
            hit = _cache.get(_key(oid, head, lead))
            if hit is not None and now - hit[1] < CACHE_TTL_SECONDS:
                _cache.move_to_end(_key(oid, head, lead))
                out[str(oid)] = hit[0]
            else:
                missing.append(int(oid))
    if not missing:
        return out
    sds = load(missing)
    fresh = {oid: order_sync_block(sds.get(oid), heads[oid][1], heads[oid][2], lead=lead) for oid in missing}
    with _lock:
        for oid, block in fresh.items():
            _cache[_key(oid, heads[oid], lead)] = (block, now)
            _cache.move_to_end(_key(oid, heads[oid], lead))
            out[str(oid)] = block
        while len(_cache) > CACHE_SIZE:
            _cache.popitem(last=False)
    return out


def clear_sync_cache(order_ids: Optional[Iterable[int]] = None) -> None:
    """캐시를 비운다(``order_ids`` 를 주면 그 주문 칸만) — 시험이 시험마다 부른다(주문 번호가 시험마다 다시 쓰인다)."""
    with _lock:
        if order_ids is None:
            _cache.clear()
            return
        drop = {int(i) for i in order_ids}
        for key in [k for k in _cache if k[0] in drop]:
            del _cache[key]
