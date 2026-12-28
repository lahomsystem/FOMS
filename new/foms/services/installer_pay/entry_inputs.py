"""설치 시공비 — 줄 입력 행 → 순수 계산 입력(설계서 §5.2.3 · §5.6.2 '2-B').

:mod:`month_view` 가 한 번에 읽은 ``InstallerPayEntry`` 행(또는 같은 칸을 가진 아무 객체)을 :mod:`lines` · :mod:`days` 가
받는 입력으로 바꾼다. 무효가 된 행(``voided_at`` 이 있는 행)은 없는 것으로 본다. 행마다 ``entry_id`` 를 실어 보내 화면이
[지우기] · [자동으로 되돌리기]에 쓴다. 순수 함수만 둔다(DB 를 부르지 않는다).
"""
from __future__ import annotations

from typing import Any, Callable, Iterable, Optional

from foms.services.installer_pay.days import DayOverride, Extra
from foms.services.installer_pay.issues import reason_for_issue_kind
from foms.services.installer_pay.item_picks import category_pick, worker_pick
from foms.services.installer_pay.line_types import AsConfirm, Dismissal, LineOverride

__all__ = ["entries_to_inputs", "split_info"]


def _snap(e: Any) -> dict:
    return e.snapshot if isinstance(getattr(e, "snapshot", None), dict) else {}


def split_info(entry: Any) -> Optional[dict[str, Any]]:
    """나눠 넣은 추가 금액이면 화면에 보일 ``{total, people, alone}``, 아니면 None. 따로 고친 행은 ``alone`` 만 True."""
    snap = _snap(entry)
    if getattr(entry, "kind", None) != "EXTRA" or not snap.get("split_id"):
        return None
    if snap.get("alone"):
        return {"total": None, "people": None, "alone": True}
    return {"total": int(snap.get("split_total") or 0), "people": int(snap.get("split_count") or 0), "alone": False}


def _first(snap: dict, *keys: str) -> Any:
    for k in keys:
        if snap.get(k) not in (None, ""):
            return snap[k]
    return None


def _override(e: Any, day: str, worker: str) -> LineOverride:
    snap = _snap(e)
    name = _first(snap, "item_name", "name")
    common = dict(entry_id=e.id, item_name=None if name is None else str(name),
                  item_units=_first(snap, "item_units", "units"))
    if str(e.override_mode or "").upper() == "RATE_UNITS":
        return LineOverride(day, worker, int(e.order_id), str(e.item_ref), units=e.override_units,
                            unit_price=None if e.override_rate is None else int(e.override_rate), **common)
    return LineOverride(day, worker, int(e.order_id), str(e.item_ref), amount=int(e.amount or 0), **common)


def _as_confirm(e: Any, day: str, worker: str, snap: dict) -> AsConfirm:
    # 줄의 기사 칸이 빈 AS 줄은 빈 칸 그대로 둬야 그 줄이 닫힌다(기사님 이름으로 바꾸면 다른 줄이 된다).
    slot = str(snap.get("slot_worker") or "") if "slot_worker" in snap else worker
    absent = bool(snap.get("absent"))
    return AsConfirm(day, int(e.order_id), slot, worker,
                     amount=0 if absent else (None if e.as_item_key else int(e.amount or 0)),
                     as_item_key=None if absent else (e.as_item_key or None), entry_id=e.id, absent=absent)


def entries_to_inputs(entries: Iterable[Any], *, canon: Optional[Callable[[str], str]] = None) -> dict[str, list]:
    """살아 있는 줄 입력 → ``{"overrides", "day_overrides", "dismissals", "as_confirms", "extras", "worker_picks",
    "category_picks"}``.

    - ``OVERRIDE`` ``ITEM`` — 금액 직접(``AMOUNT``)이면 금액, ``RATE_UNITS`` 면 자수 · 단가로 다시 셈한다. 고칠 때 적어 둔
      품목 이름 · 자수(``snapshot``)가 있으면 실어 보낸다(지금 품목과 다르면 '짝을 잃은 고침').
    - ``OVERRIDE`` ``FILL`` · ``FREIGHT`` — 그날 그 기사님 값.
    - ``DISMISS`` — ``issue_kind`` 는 화면 글('시공자 없음')과 영문 열쇠(``NO_WORKER``) 둘 다 받는다.
    - ``AS_VISIT`` — AS 항목을 골랐으면 금액은 단가표 값(행 금액은 참고), 안 골랐으면 행 금액.
    - ``AS_VISIT`` 에 ``absent`` 가 있으면 안 간 것으로 닫는다(0원 · 운임에 안 듦).
    - ``EXTRA`` — 넣을 때 정한 금액 그대로(뒤에 단가표가 바뀌어도 이미 넣은 추가 금액은 그대로).
    - ``WORKER`` · ``CATEGORY`` — 품목 하나에 정해 둔 시공자 · 분류(:mod:`item_picks`). 이름은 :mod:`lines` 가 대표 이름으로 바꾼다.

    ``canon`` (별명 → 대표 이름)을 주면 기사님 이름을 대표 이름으로 바꿔 싣는다 — 별명을 나중에 붙여도 하루 묶음
    (채움 · 운임 고침, 추가 금액)이 같은 사람으로 모인다.
    """
    out: dict[str, list] = {"overrides": [], "day_overrides": [], "dismissals": [], "as_confirms": [], "extras": [],
                            "worker_picks": [], "category_picks": []}
    for e in entries or ():
        if getattr(e, "voided_at", None) is not None:
            continue
        day = e.work_date.isoformat()
        worker = str(e.worker_name or e.worker_key or "").strip()
        worker = str(canon(worker) or "").strip() if canon and worker else worker
        kind = str(e.kind or "").upper()
        target = str(e.override_target or "").upper()
        snap = _snap(e)
        if kind == "OVERRIDE" and target == "ITEM" and e.order_id is not None:
            out["overrides"].append(_override(e, day, worker))
        elif kind == "OVERRIDE" and target in ("FILL", "FREIGHT"):
            out["day_overrides"].append(DayOverride(day, worker, target.lower(), int(e.amount or 0), entry_id=e.id))
        elif kind == "DISMISS" and e.order_id is not None:
            out["dismissals"].append(Dismissal(day, int(e.order_id), str(e.item_ref or ""),
                                               reason_for_issue_kind(e.issue_kind),
                                               str(_first(snap, "item_name", "name") or ""),
                                               _first(snap, "item_units", "units"), entry_id=e.id))
        elif kind == "AS_VISIT" and e.order_id is not None:
            out["as_confirms"].append(_as_confirm(e, day, worker, snap))
        elif kind == "EXTRA":
            out["extras"].append(Extra(day, worker, e.order_id, e.item_ref, amount=int(e.amount or 0),
                                       entry_id=e.id))
        elif kind in ("WORKER", "CATEGORY"):
            pick = worker_pick(e) if kind == "WORKER" else category_pick(e)
            if pick is not None:
                out["worker_picks" if kind == "WORKER" else "category_picks"].append(pick)
    return out
