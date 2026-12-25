"""시공 처리를 나중에 취소할 수 있게, 누르기 앞뒤의 값을 주문 문서에 적어 둔다."""

import copy
import uuid
from collections.abc import Callable
from typing import Any, Optional

from sqlalchemy.orm.attributes import flag_modified

from foms.areas.construction_work.queries.attempts import current_attempt
from foms.areas.construction_work.queries.undo import last_event_id
from foms.areas.construction_work.schemas.undo import AS_AGAIN, AS_REGISTER, KEEP, KEEP_EVIDENCE, START
from foms.areas.construction_work.service.undo_values import as_cycle_count, doc_of, remake_id, snapshot
from foms.core.clock import now_kst
from foms.services.orders.as_cycle_service import current_cycle
from foms.services.orders.item_construction_done import done_map
from foms.services.orders.remake_state import open_cycle as open_remake
from foms.services.orders.state_axes import read_logistics, read_main_stage


def capture(db: Any, order: Any) -> dict[str, Any]:
    """처리가 주문을 바꾸기 **전에** 부른다. 되돌릴 때 쓸 앞 값을 떠 둘 뿐 저장하지 않는다."""
    sd = doc_of(order)
    attempt = current_attempt(db, order.id)
    remake = open_remake(sd)
    return {
        "stage": read_main_stage(order),
        "values": snapshot(sd),
        "done_uids": sorted(done_map(sd)),
        "logistics": read_logistics(order),
        "attempt_id": attempt.id if attempt is not None else None,
        "remake": {"id": str(remake.get("cycle_id")), "status": remake.get("status")} if remake else None,
        "fail_count": len(sd.get("construction_fail_history") or []),
    }


def _push(sd: dict, entry: dict) -> None:
    """취소 기록을 맨 뒤에 쌓고 오래된 것은 버린다."""
    construction = sd.get("construction") if isinstance(sd.get("construction"), dict) else {}
    rows = [r for r in construction.get("undo") or [] if isinstance(r, dict)]
    construction["undo"] = (rows + [entry])[-KEEP:]
    if entry["action"] != START:
        construction.pop(KEEP_EVIDENCE, None)
    sd["construction"] = construction


def _entry(db: Any, order: Any, sd: dict, before: dict, *, action: str, user_id: Any,
           day: Optional[str], attempt_id: Optional[str]) -> dict[str, Any]:
    """취소 기록 한 줄. 누른 사람과 때, 누르기 앞뒤의 값을 담는다."""
    now = now_kst()
    had = set(before.get("done_uids") or [])
    return {
        "id": str(uuid.uuid4()), "action": action, "at": now.isoformat(timespec="seconds"), "by_id": user_id,
        "attempt_id": attempt_id, "stage_before": before.get("stage"), "stage_after": read_main_stage(order),
        "day": day or now.date().isoformat(),
        "before": before, "after": snapshot(sd),
        "marked": sorted(uid for uid in done_map(sd) if uid not in had),
        "as_count": as_cycle_count(sd), "remake_id": remake_id(sd),
        "event_id": last_event_id(db, order.id),
    }


def record(db: Any, order: Any, before: dict, *, action: str, user_id: Any, day: Optional[str] = None,
           attempt_id: Optional[str] = None) -> None:
    """처리가 주문을 다 바꾼 **뒤** 같은 거래에서 부른다. 취소할 수 있게 한 줄을 쌓는다.

    ``attempt_id`` 는 그 처리가 새로 만든 방문 기록이다. 비우면 앞에서 열려 있던 방문 기록을 적는다.
    """
    db.flush()
    sd = copy.deepcopy(doc_of(order))
    _push(sd, _entry(db, order, sd, before, action=action, user_id=user_id, day=day,
                     attempt_id=attempt_id or before.get("attempt_id")))
    order.structured_data = sd
    flag_modified(order, "structured_data")


def as_register_hook(db: Any, order: Any, before: dict, *, user_id: Any, closed: bool) -> Callable[[dict], None]:
    """시공 화면에서 AS 를 새로 접수할 때 함께 부를 함수. 접수와 같은 거래에서 취소 기록을 쌓는다.

    ``closed`` 는 접수하면서 시공도 완료로 닫았는지다.
    """
    def _hook(sd: dict) -> None:
        action = AS_AGAIN if as_cycle_count(sd) > 1 else AS_REGISTER
        entry = _entry(db, order, sd, before, action=action, user_id=user_id, day=None,
                       attempt_id=before.get("attempt_id"))
        entry.update(cycle_id=str((current_cycle(sd) or {}).get("cycle_id") or ""),
                     closed=bool(closed))
        _push(sd, entry)

    return _hook


def start_evidence(construction: dict, fresh: dict) -> dict:
    """시공을 시작할 때 쓸 사진 칸. 앞서 시작을 취소하며 남긴 사진이 있으면 그대로 두고, 없으면 빈 칸이다."""
    kept = construction.pop(KEEP_EVIDENCE, None)
    evidence = construction.get("evidence")
    return evidence if kept and isinstance(evidence, dict) else fresh
