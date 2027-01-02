"""생산 화면에 보일 AS 도면 고르기 — 이미 나간 지난 차수의 도면은 빼고 이번 차수 것만 남긴다(사장님 2027-01-02).

* 지난 AS 접수 건의 도면은 뺀다. 그 건이 끝난 뒤에 온 도면은 접수보다 먼저 올린 이번 도면이라 남긴다.
* 같은 건에서 미결로 다시 가는 AS 는 마지막 방문의 도면만 남긴다. 새 도면이 아직 없으면 바로 앞 방문의 도면이 나온다.
* 어느 차수 것인지 기록이 없는 도면은 늘 남긴다. 만들 도면이 안 보이는 것이 더 나쁘다.

첫 화면 줄 · 도면 장수 · 작업 시트가 함께 쓴다. 파일과 기록은 건드리지 않는다(순수 계산, 쿼리 0).
"""
from __future__ import annotations

import datetime
from typing import Any, Mapping

from foms.services.datetime_kst import parse_iso_as_utc
from foms.services.orders.as_cycle_status import AS_COMPLETED
from foms.services.orders.as_drawing import AS_DRAWING_KEY, STATUS_CANCELLED, rounds
from foms.services.orders.as_drawing_sent import last_transfer
from foms.services.orders.as_log import AS_VERDICT_UNRESOLVED, current_as_cycle_id


def _dicts(value: Any) -> list[dict]:
    return [v for v in value if isinstance(v, dict)] if isinstance(value, list) else []


def _utc(value: Any) -> datetime.datetime | None:
    """시각(글자나 datetime)을 UTC 로 읽는다. 없거나 못 읽으면 None."""
    return parse_iso_as_utc(value.isoformat() if isinstance(value, datetime.datetime) else value)


def _after(at: datetime.datetime | None, moment: datetime.datetime | None) -> bool:
    return at is not None and moment is not None and at > moment


def _round_of(entry: Mapping) -> int:
    raw = entry.get("round")
    return raw if isinstance(raw, int) and raw >= 1 else 1


class _AsTimes:
    """지금 AS 접수 건과 그 앞에서 끝난 때. 도면마다 어느 차수의 것인지 답한다."""

    def __init__(self, sd: Mapping) -> None:
        lifecycle, shipment = sd.get("as_lifecycle"), sd.get("shipment")
        log = _dicts(shipment.get("as_log")) if isinstance(shipment, Mapping) else []
        cycles = _dicts(lifecycle.get("cycles")) if isinstance(lifecycle, Mapping) else []
        self.cycle_id = current_as_cycle_id(dict(sd))
        self.first = cycles[0] if cycles else {}
        self.entries = {str(e.get("id")): e for e in log if e.get("id")}
        ends = {str(c.get("cycle_id")): _utc(tr.get("at")) for c in cycles if c.get("cycle_id") != self.cycle_id
                for tr in _dicts(c.get("transitions")) if tr.get("to") == AS_COMPLETED}
        self.ended = set(ends)  # 취소한 접수 건은 여기 없다. 그 도면은 나간 적이 없다
        self.last_end = max((at for at in ends.values() if at), default=None)
        self.failed = [(_round_of(e), _utc(e.get("ts"))) for e in log
                       if e.get("type") == "verdict" and e.get("verdict") == AS_VERDICT_UNRESOLVED
                       and e.get("deleted") is not True and e.get("cycle_id") == self.cycle_id]

    def entry_cycle(self, entry: Mapping) -> str | None:
        """기록 줄이 속한 접수 건. 첫 접수보다 먼저 적힌 줄(접수하면서 올린 도면)은 첫 건의 것이다. 모르면 None."""
        if entry.get("cycle_id"):
            return str(entry["cycle_id"])
        at, opened = _utc(entry.get("ts")), _utc(self.first.get("opened_at"))
        return str(self.first.get("cycle_id") or "") or None if at and opened and at <= opened else None

    def visit(self, cycle_id: Any, at: datetime.datetime | None, round_no: int = 0) -> int | None:
        """도면이 몇 번째 방문의 것인가.

        다시 접수하면 옛 도면도 새 기록 줄로 옮겨지므로 회차(``round_no``)는 온 때를 모를 때만 본다.

        Returns:
            지난 접수 건의 도면이면 -1, 이번 건이면 그 도면 앞에 있었던 미결 판정 수(0부터), 기록이 없어 모르면 None.
        """
        if not cycle_id or not self.cycle_id:
            return None
        if str(cycle_id) != self.cycle_id:
            if at is None:
                return -1 if str(cycle_id) in self.ended else None
            if self.last_end and at <= self.last_end:
                return -1
        return sum(_after(at, ts) if at else round_no > no for no, ts in self.failed)


def shown_as_drawings(sd: Any, office_atts: list | None = None) -> tuple[dict, list]:
    """공장에 보일 AS 도면만 남긴다. 받은 값은 고치지 않는다.

    Args:
        sd: 이미 읽은 structured_data.
        office_atts: 사무실이 올린 AS 도면 첨부.

    Returns:
        ``(sd, 첨부 목록)``. sd 는 지난 차수의 파일만 뺀 사본이라 차수 번호는 그대로다.
    """
    sd = sd if isinstance(sd, dict) else {}
    times = _AsTimes(sd)
    atts: list[tuple[Any, int | None]] = []
    for att in office_atts or []:
        entry = times.entries.get(str(getattr(att, "as_log_id", None) or ""), {})
        atts.append((att, times.visit(times.entry_cycle(entry), _utc(getattr(att, "created_at", None)), _round_of(entry))))
    teams: list[tuple[dict, list[tuple[dict, int | None]]]] = []
    for rnd in rounds(sd):  # 확인을 안 누른 차수는 다음 AS 가 이어 쓰므로 파일마다 보낸 때를 본다
        sent = (last_transfer(rnd) or {}).get("at") or rnd.get("opened_at")
        teams.append((rnd, [(f, times.visit(rnd.get("cycle_id"), _utc(f.get("at") or sent))) for f in _files(rnd)]))
    visits = [v for _a, v in atts] + [v for _r, files in teams for _f, v in files]
    shown = {None, max((v for v in visits if v is not None), default=0)} - {-1}
    block = sd.get(AS_DRAWING_KEY)
    if isinstance(block, dict):
        kept = [{**rnd, "files": [f for f, v in files if v in shown]} for rnd, files in teams]
        sd = {**sd, AS_DRAWING_KEY: {**block, "rounds": kept}}
    return sd, [a for a, v in atts if v in shown]


def _files(rnd: Mapping) -> list[dict]:
    if rnd.get("status") == STATUS_CANCELLED:
        return []
    return [f for f in _dicts(rnd.get("files")) if str(f.get("key") or "").strip()]


def team_as_files(sd: Mapping) -> list[dict]:
    """도면팀이 보낸 AS 도면 파일을 차수 순서대로 모두. 그만둔 차수는 뺀다."""
    return [f for rnd in rounds(sd) for f in _files(rnd)]
