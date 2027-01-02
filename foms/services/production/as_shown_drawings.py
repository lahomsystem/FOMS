"""생산 화면에 보일 AS 도면 고르기 — 이미 나간 지난 차수의 도면은 빼고 이번 차수 것만 남긴다(사장님 2027-01-02).

* 지난 접수 건에서 실제로 다녀온 날보다 먼저 온 도면만 뺀다. 그날이나 그 뒤에 온 도면은 이번 도면일 수 있어 남긴다.
* 같은 건에서 미결로 다시 가면 마지막 방문의 도면만 남긴다. 새 도면이 아직 없으면 바로 앞 방문의 도면이 나온다.
* 다녀온 날이나 차수의 기록이 없으면 늘 남긴다. 만들 도면이 안 보이는 것이 더 나쁘다.

첫 화면 줄 · 도면 장수 · 작업 시트가 함께 쓴다. 파일과 기록은 건드리지 않는다(순수 계산, 쿼리 0).
"""
from __future__ import annotations

import datetime
from typing import Any, Mapping

from foms.services.datetime_kst import format_datetime_kst, parse_iso_as_utc
from foms.services.orders.as_cycle_status import AS_COMPLETED
from foms.services.orders.as_drawing import AS_DRAWING_KEY, STATUS_CANCELLED, rounds
from foms.services.orders.as_drawing_sent import last_transfer
from foms.services.orders.as_log import AS_VERDICT_UNRESOLVED, current_as_cycle_id
from foms.services.orders.as_no_visit_policy import NO_VISIT_KEY

_VISIT_SET, _VISIT_OFF = "방문일 확정:", "방문일 취소"  # 방문일을 적거나 풀 때 기록 줄에 남는 글


def _dicts(value: Any) -> list[dict]:
    return [v for v in value if isinstance(v, dict)] if isinstance(value, list) else []


def _utc(value: Any) -> datetime.datetime | None:
    """시각(글자나 datetime)을 UTC 로 읽는다. 없거나 못 읽으면 None."""
    return parse_iso_as_utc(value.isoformat() if isinstance(value, datetime.datetime) else value)


def _day(value: Any) -> str:
    """시각의 한국 날짜(YYYY-MM-DD). 없거나 못 읽으면 빈 글."""
    try:
        return format_datetime_kst(_utc(value), "%Y-%m-%d") or ""
    except OverflowError:
        return ""


def _date(value: Any) -> str:
    """날짜 글 앞 열 자리. 날짜가 아니면 빈 글."""
    try:
        return datetime.date.fromisoformat(str(value or "")[:10]).isoformat()
    except ValueError:
        return ""


def _visit_plan(cycle: Mapping, lines: list[dict]) -> list[tuple[datetime.datetime, str]]:
    """그 건에서 방문일을 적은 때와 적은 날(차례대로). 푼 것은 빈 글이다.

    AS 표에서 고른 방문일은 기록 줄에만, 출고 추천으로 잡은 방문일은 접수 건에만 남아 둘을 함께 읽는다.
    """
    plan = []
    for move in _dicts(cycle.get("transitions")):
        if move.get("command") in ("AS_SCHEDULE", "AS_UNSCHEDULE"):
            payload = move.get("payload")
            plan.append((_utc(move.get("at")), _date(payload.get("visit_date")) if isinstance(payload, Mapping) else ""))
    for line in lines:
        text = str(line.get("text") or "")
        if line.get("type") == "system" and text.startswith((_VISIT_SET, _VISIT_OFF)):
            plan.append((_utc(line.get("ts")), _date(text.removeprefix(_VISIT_SET).strip())))
    return sorted((at, day) for at, day in plan if at)


def _gone_by(cycle: Mapping, lines: list[dict], end: datetime.datetime | None, done: str = "") -> str:
    """``end`` 에 끝난 방문을 실제로 다녀온 날. 이날보다 앞서 온 도면만 나간 것이 확실하다. 기록이 없으면 빈 글.

    끝냈다고 누른 때는 쓰지 않는다. 늦게 누르거나 두 번 누르면 그 사이에 온 다음 도면까지 지난 것이 된다.

    Args:
        cycle: AS 접수 건.
        lines: 그 건의 기록 줄(지운 줄은 뺀 것).
        end: 완료나 미결을 누른 때.
        done: 누른 사람이 고른 완료일. 누른 날과 같으면 고른 것인지 알 수 없어 쓰지 않는다.
    """
    if end is None:
        return ""
    plan = [(_day(at), day) for at, day in _visit_plan(cycle, lines) if at <= end]
    moved = [at for at, _d in plan[1:]] + [""]  # 그날이 오기 전(그날 포함)에 옮기거나 푼 방문일은 다녀온 날이 아니다
    visited = max((d for (_at, d), at in zip(plan, moved) if d and d <= _day(end) and (not at or d < at)), default="")
    return min(filter(None, (visited, done if done < _day(end) else "")), default="")  # 둘이 다르면 이른 날만 확실하다


class _AsTimes:
    """AS 방문마다 실제로 다녀온 날. 도면마다 어느 차수의 것인지 답한다."""

    def __init__(self, sd: Mapping) -> None:
        lifecycle, shipment = sd.get("as_lifecycle"), sd.get("shipment")
        log = _dicts(shipment.get("as_log")) if isinstance(shipment, Mapping) else []
        cycles = _dicts(lifecycle.get("cycles")) if isinstance(lifecycle, Mapping) else []
        self.cycle_id = current_as_cycle_id(dict(sd))
        self.first = cycles[0] if cycles else {}
        self.entries = {str(e.get("id")): e for e in log if e.get("id")}
        self.failed: list[str] = []  # 이번 건에서 미결로 끝난 방문마다 다녀온 날
        past: list[str] = []
        for cycle in cycles:
            lines = [e for e in log if e.get("deleted") is not True and self.entry_cycle(e) == str(cycle.get("cycle_id"))]
            days = [_gone_by(cycle, lines, _utc(e.get("ts"))) for e in lines
                    if e.get("type") == "verdict" and e.get("verdict") == AS_VERDICT_UNRESOLVED]
            if cycle.get("cycle_id") == self.cycle_id:
                self.failed = days
                continue
            ends = [t for t in _dicts(cycle.get("transitions")) if t.get("to") == AS_COMPLETED]
            if ends and not cycle.get(NO_VISIT_KEY):
                days.append(_gone_by(cycle, lines, _utc(ends[-1].get("at")), _date(cycle.get("completed_date"))))
            past += days
        self.last_gone = max(past, default="")

    def entry_cycle(self, entry: Mapping) -> str | None:
        """기록 줄이 속한 접수 건. 첫 접수보다 먼저 적힌 줄(접수하면서 올린 도면)은 첫 건의 것이다. 모르면 None."""
        if entry.get("cycle_id"):
            return str(entry["cycle_id"])
        at, opened = _utc(entry.get("ts")), _utc(self.first.get("opened_at"))
        return str(self.first.get("cycle_id") or "") or None if at and opened and at <= opened else None

    def visit(self, cycle_id: Any, at: Any) -> int | None:
        """도면이 몇 번째 방문의 것인가.

        Returns:
            지난 접수 건 때 나간 도면이면 -1, 아니면 이번 건에서 그 도면 없이 다녀온 미결 방문 수(0부터), 몰라서 못 가르면 None.
        """
        day = _day(at)
        if not cycle_id or not self.cycle_id or not day:
            return None
        if day < self.last_gone:  # 다시 접수할 때 이번 건으로 옮겨진 지난 도면도 여기서 걸린다
            return -1
        return sum(not day < gone for gone in self.failed)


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
        atts.append((att, times.visit(times.entry_cycle(entry), getattr(att, "created_at", None))))
    teams: list[tuple[dict, list[tuple[dict, int | None]]]] = []
    for rnd in rounds(sd):  # 확인을 안 누른 차수는 다음 AS 가 이어 쓰므로 파일마다 보낸 때를 본다
        sent = (last_transfer(rnd) or {}).get("at") or rnd.get("opened_at")
        teams.append((rnd, [(f, times.visit(rnd.get("cycle_id"), f.get("at") or sent)) for f in _files(rnd)]))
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
