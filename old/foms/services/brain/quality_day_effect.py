"""낮 연결을 켜기 전 · 켠 뒤 비교(설계서 2026-12-12 learn-link-day · 사장님 12-14 '켜기 전과 켠 뒤 비교 표').

사람이 낮에 승인한 지식이 승인한 그날 이어지는 비율이 낮 연결(PR #1135)을 켠 날 앞뒤로 얼마나 달라졌나를 만든 이별로 센다.
같은 때 AI 가 바로 반영한 평소 지식(승인자 없음)은 비교용 — 이쪽은 크게 안 바뀌어야 효과를 낮 연결 덕으로 본다.

- 기간은 30일 창이 아니라 날짜로 못 박는다: 켜기 전 = :data:`BEFORE_START` ~ :data:`BEFORE_END`, 켠 뒤 = :data:`DAY_LINK_START` ~ 오늘(한국
  날짜, 양끝 포함). 창이 흘러가도 비교 기준이 안 변한다.
- ``human`` = 첫 판을 사람이 승인한 지식(묶음 포함). 낮 이음 대상만 센다 — 종류 :data:`DAY_SOURCE_TYPES` 넷 · 한국
  :data:`NIGHT_HOURS` 밖 승인. '그날 연결' = 승인한 한국 날짜 안에 잇기가 생김. 날짜는 승인한 날.
- ``auto`` = 승인자 없이 AI 가 바로 반영한 평소 지식(옛 지식 · 묶음 · 사람이 쓴 것 · 넷 밖 종류 뺌). '그날 연결' = 생긴 날 안에 잇기. 날짜는 생긴 날.

brain 이 cs_agent 를 부르면 거꾸로 기대는 길이라 종류 · 시간대는 여기 따로 두고, 시험이 cs_agent 쪽 값과 같은지 묶는다.
읽기만 한다(질의 둘 — 첫 판 줄 · 그 기간 잇기).
"""

from __future__ import annotations

import datetime
from typing import Any, Callable, Optional

from sqlalchemy import select

from foms.persistence.brain.models import BrainChange, BrainLink, BrainObject
from foms.services.brain.store import kst_day

#: 낮 이음 대상 종류 — cs_agent 의 ``handoff_learning_link_born.SOURCE_TYPES`` 와 같아야 한다(시험이 묶음).
DAY_SOURCE_TYPES: tuple[str, ...] = ("fact", "policy", "situation", "build_rule")
#: 낮 이음이 쉬는 한국 시각(0시 이상 7시 앞) — ``handoff_learning.WINDOW_HOURS`` 와 같아야 한다(시험이 묶음).
NIGHT_HOURS = (0, 7)
#: 낮 승인 잇기가 운영에 켜진 날(한국, PR #1135) — 켠 뒤 기간의 첫날.
DAY_LINK_START = datetime.date(2026, 12, 12)
#: 켜기 전 기간(한국 날짜, 양끝 포함) — 밤 잇기가 들어온 날(11-27)부터 켜기 바로 전날까지.
BEFORE_START = datetime.date(2026, 11, 27)
BEFORE_END = DAY_LINK_START - datetime.timedelta(days=1)
LANES = ("human", "auto")
PERIODS = ("before", "after")


def _period(day: datetime.date, today: datetime.date) -> Optional[str]:
    """한국 날짜가 켜기 전 · 켠 뒤 기간 어디인가(어디도 아니면 ``None``)."""
    if BEFORE_START <= day <= BEFORE_END:
        return "before"
    return "after" if DAY_LINK_START <= day <= today else None


def _cell(new: int = 0, linked: int = 0, days: int = 0) -> dict[str, Any]:
    return {"new": new, "linked": linked, "pct": round(100 * linked / new) if new else None, "days": days}


def _first_rows(session: Any, alive: set[str], cutoff: datetime.datetime) -> list[Any]:
    """첫 판(version 1)이 cutoff 뒤에 생긴 살아 있는 지식 — 키 · 종류 · 만든 이 · 생긴 때 · 승인한 사람 · 승인한 때."""
    return [row for row in session.execute(
        select(BrainObject.item_key, BrainObject.item_type, BrainObject.created_by, BrainObject.recorded_at,
               BrainChange.decided_by, BrainChange.decided_at)
        .outerjoin(BrainChange, BrainChange.id == BrainObject.change_id)
        .where(BrainObject.version == 1, BrainObject.recorded_at >= cutoff)).all() if row.item_key in alive]


def _maker(created_by: Any) -> str:
    """만든 이 — 사람은 ``user`` 한 칸(번호는 내지 않는다), 에이전트 · 옮기기는 이름 그대로."""
    return "user" if str(created_by).startswith("user:") else str(created_by)


def _tied_days(session: Any, seen: set[str], cutoff: datetime.datetime, keys: set[str],
               countable: Callable[[str, str, set[str]], bool]) -> dict[str, datetime.date]:
    """키마다 가장 이른 잇기 한국 날짜(셀 수 있는 잇기만)."""
    out: dict[str, datetime.date] = {}
    if not keys:
        return out
    for from_key, to_key, at in session.execute(
            select(BrainLink.from_key, BrainLink.to_key, BrainLink.recorded_at).where(BrainLink.recorded_at >= cutoff)).all():
        if not countable(from_key, to_key, seen):
            continue
        day = kst_day(at)
        for key in (from_key, to_key):
            if key in keys:
                out[key] = min(day, out.get(key, day))
    return out


def day_link_effect(session: Any, alive: set[str], seen: set[str], today: datetime.date, *,
                    batch_of: Callable[[dict[str, datetime.datetime], dict[str, str]], set[str]],
                    countable: Callable[[str, str, set[str]], bool]) -> dict[str, Any]:
    """``{만든 이: {"human"|"auto": {"before"|"after": {"new", "linked", "pct", "days"}}}}`` — 모듈 설명의 두 줄 · 두 기간.

    ``alive`` 는 보는 사람이 볼 수 있는 살아 있는 지식 키, ``seen`` 은 볼 수 있는 키 전부(잇기 끝 판정용). ``batch_of`` 는 몰아 넣은
    무리 판정(:func:`.quality._batch_keys`), ``countable`` 은 셀 수 있는 잇기 판정(:func:`.quality._countable`). ``days`` 는 그 칸에 든
    지식이 생긴(사람 승인 몫은 승인한) 서로 다른 한국 날짜 수."""
    cutoff = datetime.datetime.combine(BEFORE_START, datetime.time()) - datetime.timedelta(hours=9)  # 그날 0시(한국) → UTC
    rows = _first_rows(session, alive, cutoff)
    makers = {row.item_key: _maker(row.created_by) for row in rows}
    batch = batch_of({row.item_key: row.recorded_at for row in rows}, makers)
    picked: list[tuple[str, str, str, datetime.date, str]] = []  # (키, 만든 이, 줄, 날짜, 기간)
    for row in rows:
        human = row.decided_by is not None
        at = row.decided_at if human and row.decided_at is not None else row.recorded_at
        day = kst_day(at)
        if human:
            night = NIGHT_HOURS[0] <= (at + datetime.timedelta(hours=9)).hour < NIGHT_HOURS[1]
            if row.item_type not in DAY_SOURCE_TYPES or night:
                continue  # 낮 이음 대상이 아니다
        elif makers[row.item_key] == "user" or row.item_key in batch or row.item_type not in DAY_SOURCE_TYPES:
            continue  # 사람이 직접 쓴 것 · 몰아 넣은 묶음 · 다른 종류는 비교 줄에 넣지 않는다(같은 종류끼리 견준다)
        period = _period(day, today)
        if period is not None:
            picked.append((row.item_key, makers[row.item_key], "human" if human else "auto", day, period))
    tied = _tied_days(session, seen, cutoff, {key for key, *_rest in picked}, countable)
    sums: dict[tuple[str, str, str], list[Any]] = {}
    for key, maker, lane, day, period in picked:
        acc = sums.setdefault((maker, lane, period), [0, 0, set()])
        acc[0] += 1
        acc[1] += int(key in tied and tied[key] <= day)
        acc[2].add(day)
    out: dict[str, Any] = {}
    for maker in sorted({m for m, _lane, _when in sums}):
        out[maker] = {lane: {when: _cell(*_totals(sums.get((maker, lane, when)))) for when in PERIODS} for lane in LANES}
    return out


def _totals(acc: Optional[list[Any]]) -> tuple[int, int, int]:
    """모아 센 칸 → (새 지식 수, 그날 이어진 수, 서로 다른 날 수) — 빈 칸은 0 셋."""
    return (acc[0], acc[1], len(acc[2])) if acc else (0, 0, 0)
