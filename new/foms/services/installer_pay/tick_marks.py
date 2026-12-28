"""설치 시공비 — 회계 체크(``TICK``) 행에 적힌 것 읽기(사장님 12-28 "2명이 체크를 하게").

한 줄의 체크는 행 하나다. 처음 체크한 사람은 ``created_by_user_id``, 두 번째 사람은 ``snapshot.second`` ``{by, at}`` 에 적는다.
둘 다 있으면 그 줄은 확인 완료이고 잠긴다(:mod:`line_locks`). 표를 바꾸지 않는다.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Mapping, Optional

KIND_TICK = "TICK"
_ITEM_NAME_MAX = 200


def _num(value: Any) -> Optional[float]:
    """자수 · 금액을 같은 꼴로 — 숫자로 읽히면 소수 둘째 자리까지, 아니면 None."""
    if value is None or isinstance(value, bool) or value == "":
        return None
    try:
        return round(float(value), 2)
    except (TypeError, ValueError):
        return None


def snapshot_of(line: Any) -> Optional[dict[str, Any]]:
    """줄(또는 화면이 보낸 줄 내용) → 비교용 ``{item_name, units, amount}``. 사전이 아니면 None.

    넣을 때(화면이 보낸 값)와 읽을 때(서버가 셈한 줄) 같은 함수를 지나게 해서 모양 차이로 '바뀜'이 뜨지 않게 한다.
    """
    if not isinstance(line, Mapping):
        return None
    return {"item_name": str(line.get("item_name") or "").strip()[:_ITEM_NAME_MAX],
            "units": _num(line.get("units")), "amount": _num(line.get("amount"))}


def with_second(snapshot: Any, user_id: int, at: datetime) -> dict[str, Any]:
    """체크할 때의 줄 내용에 두 번째로 체크한 사람을 더한다."""
    return {**(snapshot if isinstance(snapshot, dict) else {}), "second": {"by": int(user_id), "at": at.isoformat()}}


def second_of(tick: Any) -> Optional[tuple[int, datetime]]:
    """두 번째로 체크한 사람의 번호와 때. 한 사람만 체크했으면 None."""
    second = tick.snapshot.get("second") if isinstance(tick.snapshot, dict) else None
    return (int(second["by"]), datetime.fromisoformat(second["at"])) if isinstance(second, dict) else None
