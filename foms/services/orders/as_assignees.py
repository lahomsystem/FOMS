"""AS 차수마다 맡은 기사 이력 · 이력 한 줄("최초 고동일 › AS 이기복 › AS 김대수") — 서버 한 곳.

설계서 ``2026-12-22-as-main-installer-visible`` §3. 화면(주문 상세 · 시공 · 완료 탭)은 이 모듈이 만든 값만 그대로 보여 준다.

데이터 모양(``as_lifecycle.cycles[]`` 한 차수 안)::

    "opened_by_name": "박사무",
    "assignees": [
        {"names": ["이기복"], "at": "2026-12-22T01:02:03", "by_id": 12, "by": "박사무", "via": "register"},
        {"names": ["김대수"], "at": "...", "by_id": 12, "by": "박사무", "via": "seal"}
    ]

``via`` 는 기록한 길이다 — ``register``(접수 창에서 고름) · ``seal``(차수를 닫을 때 그때 시공자 칸을 굳힘) ·
``as_tab`` · ``shipment`` · ``order``(접수 뒤 기사를 바꾼 길 — 이어 붙이기 :func:`note_assign_on_change`).
차수 핵심 칸처럼 지우지 않고 덧붙이기만 한다. 접수를 취소하면 차수가 ``cancelled_cycles`` 로 가면서 같이 빠진다.

이 모듈은 순수 함수다(세션 · 요청 없음). ``as_cycle_service`` 가 접수 · 완료 때 부른다.
"""
from __future__ import annotations

import copy
from typing import Any, Dict, List, Optional

from foms.services.shipment.item_workers import clean_names, norm_name
from foms.services.shipment.main_installers import MAIN_INSTALLERS_KEY, built_by_last_register, has_main

ASSIGNEES_KEY = "assignees"
OPENED_BY_NAME_KEY = "opened_by_name"
VIA_REGISTER = "register"
VIA_SEAL = "seal"
HISTORY_SEP = " › "
HISTORY_JOIN = " · "


def _shipment(sd: Any) -> Dict[str, Any]:
    shipment = sd.get("shipment") if isinstance(sd, dict) else None
    return shipment if isinstance(shipment, dict) else {}


def _cycles(sd: Any) -> List[Dict[str, Any]]:
    lifecycle = sd.get("as_lifecycle") if isinstance(sd, dict) else None
    cycles = lifecycle.get("cycles") if isinstance(lifecycle, dict) else None
    return [c for c in cycles if isinstance(c, dict)] if isinstance(cycles, list) else []


def _same(a: List[str], b: List[str]) -> bool:
    return [norm_name(x) for x in a] == [norm_name(x) for x in b]


def recorded_assignees(cycle: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """차수에 적힌 맡은 기사 이력(읽기 전용 사본)."""
    raw = cycle.get(ASSIGNEES_KEY) if isinstance(cycle, dict) else None
    return [copy.deepcopy(e) for e in raw if isinstance(e, dict)] if isinstance(raw, list) else []


def last_assigned_names(cycle: Optional[Dict[str, Any]]) -> List[str]:
    """차수에 마지막으로 적힌 기사 이름(없으면 빈 목록)."""
    entries = recorded_assignees(cycle)
    return clean_names(entries[-1].get("names")) if entries else []


def append_assignee(cycle: Dict[str, Any], names: Any, *, at: str, by_id: Optional[int], by: str, via: str) -> bool:
    """차수에 맡은 기사 한 줄을 덧붙인다. 이름이 없거나 마지막 기록과 같으면 안 적고 False.

    Args:
        cycle: 고칠 차수(그 자리에서 바뀐다). names: 기사 이름들. at: ISO 시각. by_id · by: 적은 사람. via: 길.
    """
    cleaned = clean_names(names)
    if not cleaned or _same(cleaned, last_assigned_names(cycle)):
        return False
    entries = cycle.get(ASSIGNEES_KEY)
    if not isinstance(entries, list):
        entries = []
        cycle[ASSIGNEES_KEY] = entries
    entries.append({"names": cleaned, "at": at, "by_id": by_id, "by": by or "", "via": via})
    return True


def seal_assignees(sd: Dict[str, Any], cycle: Optional[Dict[str, Any]], *, at: str,
                   by_id: Optional[int], by: str) -> bool:
    """차수를 닫을 때(다음 접수 직전 · 완료) 그때 시공자 칸을 차수 이력에 굳힌다.

    시공자 칸이 비었으면 안 적는다. 이력이 하나도 없는데 시공자 칸이 본 시공자와 같으면(본 시공자가 그대로 간 건)
    안 적는다 — 이력 한 줄이 "최초" 와 "AS" 에 같은 사람을 따로 적는 일은 접수 창에서 고른 건만 한다.
    """
    if not isinstance(cycle, dict):
        return False
    now_names = clean_names(_shipment(sd).get("construction_workers"))
    if not now_names:
        return False
    if not recorded_assignees(cycle) and _same(now_names, clean_names(_shipment(sd).get(MAIN_INSTALLERS_KEY))):
        return False
    return append_assignee(cycle, now_names, at=at, by_id=by_id, by=by, via=VIA_SEAL)


def note_assign_on_change(old_sd: Any, new_sd: Dict[str, Any], *, at: str, by_id: Optional[int],
                          by: str, via: str) -> bool:
    """접수 뒤 시공자 칸이 바뀌었으면 지금 차수 이력에 이어 붙인다(``via`` = as_tab · shipment · order).

    접수 뒤 기사를 바꾸는 길 셋(필드 수정 · 출고 쓰기 · 주문 쓰기)이 ``keep_main_on_change`` 바로 옆에서 부른다.
    지금 차수가 없거나 이미 끝났으면 아무것도 안 한다.
    """
    old_names = clean_names(_shipment(old_sd).get("construction_workers"))
    new_names = clean_names(_shipment(new_sd).get("construction_workers"))
    if _same(old_names, new_names) or not new_names:
        return False
    # 본 시공 전에 받은 AS(생산 · 시공 단계 — 본 시공자 칸이 아직 없다)에서 시공팀을 바로잡는 일은 AS 기사가 아니다.
    # ``keep_main_on_change`` 와 같은 막음: 본 시공일이 그 접수 날 이전(같은 날 포함)일 때만 AS 기사로 적는다.
    if not has_main(old_sd) and not built_by_last_register(old_sd):
        return False
    lifecycle = new_sd.get("as_lifecycle") if isinstance(new_sd, dict) else None
    current_id = lifecycle.get("current_cycle_id") if isinstance(lifecycle, dict) else None
    cycle = next((c for c in _cycles(new_sd) if current_id and c.get("cycle_id") == current_id), None)
    if cycle is None:
        return False
    from foms.services.orders.as_cycle_service import AS_COMPLETED, cycle_status  # 순환 import 피함
    if cycle_status(cycle) == AS_COMPLETED:  # 끝난 차수는 굳어 있다 — 그 뒤 바뀐 칸은 다음 접수 때 굳힌다
        return False
    return append_assignee(cycle, new_names, at=at, by_id=by_id, by=by, via=via)


def _open_current(sd: Any, cycle: Dict[str, Any]) -> bool:
    """이 차수가 지금 차수이고 아직 안 끝났는가."""
    lifecycle = sd.get("as_lifecycle") if isinstance(sd, dict) else None
    current_id = lifecycle.get("current_cycle_id") if isinstance(lifecycle, dict) else None
    if not current_id or cycle.get("cycle_id") != current_id:
        return False
    from foms.services.orders.as_cycle_service import AS_COMPLETED, cycle_status  # 순환 import 피함
    return cycle_status(cycle) != AS_COMPLETED


def _live_names(sd: Any, cycle: Dict[str, Any]) -> List[str]:
    """열린 지금 차수면 지금 시공자 칸 — 마지막 기록과 다를 때만(설계서 §3.3 둘째 겹, 기록이 빠진 길을 메운다)."""
    now_names = clean_names(_shipment(sd).get("construction_workers"))
    if not now_names or _same(now_names, last_assigned_names(cycle)) or not _open_current(sd, cycle):
        return []
    return now_names


def cycle_assignee_names(sd: Any, cycle: Dict[str, Any]) -> List[str]:
    """한 차수에서 맡은 기사 이름(맡은 순서). 근거 순서는 ① 차수 이력 ② 완료 줄의 처리한 사람(지운 줄 빼고)
    ③ 다음 차수 접수가 덮기 전 시공자 칸 ④ 마지막 차수면 지금 시공자 칸. 열린 지금 차수는 지금 시공자 칸이
    마지막 기록과 다르면 그 이름을 가장 새 이름으로 덧붙인다."""
    names: List[str] = []
    for entry in recorded_assignees(cycle):
        names = _union(names, clean_names(entry.get("names")))
    cycle_id = cycle.get("cycle_id")
    for log in _shipment(sd).get("as_log") or []:
        if (isinstance(log, dict) and log.get("type") == "completion" and not log.get("deleted")
                and cycle_id and log.get("cycle_id") == cycle_id):
            names = _union(names, clean_names([log.get("by")]))
    if names:
        return _union(names, _live_names(sd, cycle))
    cycles = _cycles(sd)
    index = next((i for i, c in enumerate(cycles) if c is cycle or c.get("cycle_id") == cycle_id), -1)
    if 0 <= index < len(cycles) - 1:
        prior = cycles[index + 1].get("pre_register")
        before = (prior or {}).get("construction_workers") if isinstance(prior, dict) else None
        return clean_names((before or {}).get("before")) if isinstance(before, dict) else []
    if index == len(cycles) - 1:
        return clean_names(_shipment(sd).get("construction_workers"))
    return []


def _union(base: List[str], more: List[str]) -> List[str]:
    seen = {norm_name(n) for n in base}
    return base + [n for n in more if norm_name(n) not in seen]


def build_history_line(sd: Any) -> str:
    """이력 한 줄 — "최초 고동일 › AS 이기복 › AS 김대수".

    규칙(설계서 §3.5): AS 차수가 없으면 빈 글. ``최초 <본 시공자>`` 로 시작하고 차수 순서대로 ``AS <이름>``.
    한 차수에서 둘이 맡았으면 ``AS 이기복 · 김대수``. 바로 이어진 같은 AS 이름은 합치고 ``최초`` 와 ``AS`` 는 합치지 않는다.
    이름 없는 차수는 건너뛴다. 취소한 접수(``cancelled_cycles``)는 읽지 않는다. 본 시공자 칸이 비었으면 빈 글.
    """
    cycles = _cycles(sd)
    if not cycles:
        return ""
    shipment = _shipment(sd)
    main = clean_names(shipment.get(MAIN_INSTALLERS_KEY))
    if not main:
        return ""
    parts: List[str] = ["최초 " + HISTORY_JOIN.join(main)]
    previous = ""
    for cycle in cycles:
        names = cycle_assignee_names(sd, cycle)
        if not names:
            continue
        token = "AS " + HISTORY_JOIN.join(names)
        if token == previous:
            continue
        parts.append(token)
        previous = token
    return HISTORY_SEP.join(parts) if len(parts) > 1 else ""


__all__ = [
    "ASSIGNEES_KEY", "OPENED_BY_NAME_KEY", "VIA_REGISTER", "VIA_SEAL", "append_assignee", "build_history_line",
    "cycle_assignee_names", "last_assigned_names", "note_assign_on_change", "recorded_assignees", "seal_assignees",
]
