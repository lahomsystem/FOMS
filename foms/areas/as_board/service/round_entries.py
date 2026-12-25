"""AS 기록을 건과 회차에 따라 갈라 담는다."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from foms.areas.as_board.service.round_parts import (
    _absorb_cycle_key,
    _classify_system_entry,
    _entry_cycle,
    _entry_round,
)
from foms.areas.as_visits.service.log import _legacy_entries_from_content
from foms.areas.as_visits.service.log_view import decorate_entry
from foms.services.orders.as_installer_done import installer_done_entry

Decorate = Callable[[dict], dict[str, Any]]
# 버킷 열쇠 = (cycle_id, round). 건 표식이 없는 옛 항목은 cycle_id 자리가 '' 다.
Key = tuple[str, int]


@dataclass
class RoundEntries:
    """갈라 담은 기록. 표 줄은 ``(시각, as_log 순번, 항목)`` 이다."""

    first_receptions: dict[str, tuple[int, int, dict]] = field(default_factory=dict)
    legacy: list[dict] = field(default_factory=list)
    histories: dict[str, list[dict]] = field(
        default_factory=lambda: {"visit": [], "availability": [], "billing": [], "other": []})
    people: dict[Key, list[tuple[str, int, dict]]] = field(default_factory=dict)
    systems: dict[Key, list[dict]] = field(default_factory=dict)
    verdicts: dict[Key, dict] = field(default_factory=dict)
    completions: dict[str, dict] = field(default_factory=dict)
    human_count: int = 0


def decorate_with_files(files_map: dict[str, list[dict]]) -> Decorate:
    """``decorate_entry`` 에 그 기록과 묶인 첨부(files)까지 붙이는 함수를 만든다."""

    def decorate(entry: dict) -> dict[str, Any]:
        out = decorate_entry(entry)
        files = files_map.get(str(entry.get("id") or ""))
        if files:
            out["files"] = list(files)
        return out

    return decorate


def _installer_done_cycles(sd: dict) -> dict[str, str]:
    """기사님이 직접 끝낸 건의 완료 줄 ``{항목 id: 건 id}``.

    이 줄은 회차 줄이 아니라 건마다 초록 "AS 완료" 블록으로 뽑는다.
    """
    found: dict[str, str] = {}
    lifecycle = sd.get("as_lifecycle") if isinstance(sd.get("as_lifecycle"), dict) else {}
    for cyc in lifecycle.get("cycles") or []:
        done = installer_done_entry(sd, cyc) if isinstance(cyc, dict) else None
        if done and done.get("id"):
            found[str(done["id"])] = str(cyc.get("cycle_id") or "")
    return found


def _put_verdict(out: RoundEntries, key: Key, entry: dict) -> None:
    """같은 회차를 다시 판정(정정)하면 마지막 판정이 이긴다. 이전 판정은 기록 표에 남는다."""
    prev = out.verdicts.get(key)
    if prev is not None:
        out.people.setdefault(key, []).append((prev.get("ts") or "", -1, prev))
    out.verdicts[key] = entry


def sort_round_entries(sd: dict, entries: list, decorate: Decorate) -> RoundEntries:
    """지우지 않은 기록을 접수 · 옛 글 · 시스템 · 판정 · 완료 · 나머지로 가른다."""
    out = RoundEntries()
    if not entries:
        # as_log 가 아직 없는 주문: as_content 를 읽기 전용 옛 글로 바꿔 보여 준다(저장하지 않는다).
        # 없으면 이전 기록이 차트에서 통째로 사라진다.
        out.legacy = [decorate(x) for x in _legacy_entries_from_content(sd.get("shipment") or {})]
    # 건이 하나뿐인 주문에서는 표식 없는 옛 기록도 그 건 몫이다(_absorb_cycle_key).
    absorb_cycle = _absorb_cycle_key(sd)
    done_cycles = _installer_done_cycles(sd)
    for idx, e in enumerate(entries):
        if not isinstance(e, dict) or e.get("deleted") is True:
            continue
        key = (_entry_cycle(e) or absorb_cycle, _entry_round(e))
        etype = e.get("type")
        entry_id = str(e.get("id") or "")
        if entry_id in done_cycles:
            out.human_count += 1
            out.completions[done_cycles[entry_id]] = decorate(e)
        elif e.get("legacy") is True:
            out.legacy.append(decorate(e))
        elif etype == "system":
            out.histories[_classify_system_entry(str(e.get("text") or ""))].append(decorate(e))
            out.systems.setdefault(key, []).append(e)
        elif etype == "reception" and key[0] not in out.first_receptions:
            out.human_count += 1
            out.first_receptions[key[0]] = (idx, key[1], e)  # 건마다 첫 접수 = 그 건의 접수 원문
        elif etype == "verdict":
            out.human_count += 1
            _put_verdict(out, key, e)
        else:
            out.human_count += 1
            out.people.setdefault(key, []).append((e.get("ts") or "", idx, e))
    return out
