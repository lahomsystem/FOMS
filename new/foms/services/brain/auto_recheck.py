"""저절로 넣은 연결 한 주 다시 확인(설계 글 ``docs/specs/2026-12-08-brain-inbox-ask-redesign_SPEC.md`` 일 5 · D362).

일주일에 한 번 관리자 스크립트(``scripts/maintenance/brain_auto_lane.py --weekly``)가 부른다.

1. **끄기 판정**: 저절로 넣은 연결을 다시 물은 카드(근거 칸에 :data:`.constants.AUTO_RECHECK_TAG`)에 사람이 '아니요'(빼기 · 옮기기)로 답한
   수를 연결 종류별로 센다. 그 종류를 마지막으로 켠 때(:func:`.auto_switch.since_of`) 이후 답만 센다. :data:`.auto_switch.WRONG_MAX` 를
   **넘으면**(3장부터) 그 종류의 저절로 넣기를 끈다(:func:`.auto_switch.turn_off`) — 끈 종류는 가르기에서 묶음이 된다. 감사 줄 한 줄.
2. **다시 확인 다섯 장**: 지난 7일에 저절로 넣은 연결(제안 줄 ``gates["auto_why"]`` 가 있는 것) 가운데 아직 안 물은 것에서 종류가 골고루
   섞이게 5장을 골라, 기존 다시 보기 틀(:func:`.link_recheck._file`)로 올린다. 하루 상한(:data:`.constants.RECHECK_PER_DAY`)은 11-13 표본과
   나눠 쓴다. 이미 지워진 연결은 올리지 않는다.
쓰기 · 내는 것은 수 · 코드뿐. 커밋은 부르는 쪽 몫이다.
"""

from __future__ import annotations

import datetime
import random
from typing import Any

from sqlalchemy import select

from foms.persistence.brain.models import BrainChange
from foms.services.brain.auto_switch import WRONG_MAX, off_kinds, since_of, turn_off
from foms.services.brain.constants import (
    AUTO_RECHECK_MEANING, AUTO_RECHECK_TAG, AUTO_WHY, CHANGE_APPLIED, OP_LINK_ADD, RECHECK_ACTION, RECHECK_PER_DAY,
)
from foms.services.brain.link_recheck import Candidate, _carded, _file, is_auto_card, posted_today
from foms.services.brain.store import kst_day
from models import SecurityLog

__all__ = ["WEEK_DAYS", "WEEK_PICKS", "picks", "run_weekly", "turn_off_many", "wrong_counts"]

WEEK_DAYS, WEEK_PICKS = 7, 5


def wrong_counts(session: Any) -> dict[str, int]:
    """저절로 넣은 연결을 다시 물은 카드에서 사람이 '아니요'(반영된 빼기 카드)로 답한 수 — 종류별(켠 때 이후만)."""
    rows = session.execute(select(BrainChange.link_kind, BrainChange.decided_at, BrainChange.evidence).where(
        BrainChange.action == RECHECK_ACTION, BrainChange.status == CHANGE_APPLIED)).all()
    out: dict[str, int] = {}
    since: dict[str, Any] = {}
    for kind, decided_at, evidence in rows:
        if not is_auto_card(evidence):
            continue
        if kind not in since:
            since[kind] = since_of(session, kind)
        if since[kind] is None or (decided_at is not None and decided_at > since[kind]):
            out[kind] = out.get(kind, 0) + 1
    return out


def picks(session: Any, now: datetime.datetime, *, size: int = WEEK_PICKS) -> list[Candidate]:
    """다시 물을 저절로 넣은 연결 ``size`` 장 — 종류마다 돌아가며(씨앗 값 = 한국 날짜, 같은 날 다시 돌려도 같은 표본)."""
    cutoff = now - datetime.timedelta(days=WEEK_DAYS)
    carded = _carded(session)
    pool: dict[str, list[Candidate]] = {}
    for change in session.scalars(select(BrainChange).where(
            BrainChange.status == CHANGE_APPLIED, BrainChange.op == OP_LINK_ADD, BrainChange.decided_at >= cutoff)
            .order_by(BrainChange.id)):
        if (change.gates or {}).get(AUTO_WHY) and change.id not in carded:
            pool.setdefault(change.link_kind, []).append(
                Candidate(int(change.id), change.link_kind, change.link_from, change.link_to, change.link_kind, False, 0))
    rng = random.Random(kst_day(now).toordinal())
    order = sorted(pool)
    for kind in order:
        rng.shuffle(pool[kind])
    out: list[Candidate] = []
    while len(out) < size and any(pool[kind] for kind in order):
        for kind in order:
            if pool[kind] and len(out) < size:
                out.append(pool[kind].pop(0))
    return out


def turn_off_many(session: Any, now: datetime.datetime) -> dict[str, int]:
    """'아니요'가 :data:`.auto_switch.WRONG_MAX` 를 넘은 종류 가운데 아직 켜진 것을 끈다 — 종류 → 센 수."""
    already = off_kinds(session)
    turned = {kind: n for kind, n in sorted(wrong_counts(session).items()) if n > WRONG_MAX and kind not in already}
    for kind, n in turned.items():
        turn_off(session, kind, now=now, wrong=n)
        session.add(SecurityLog(user_id=None, action="BRAIN_AUTO_LANE_OFF", target_type="brain_auto_lane", target_id=None,
                                timestamp=now, message=f"BRAIN_AUTO_LANE_OFF kind={kind} wrong={n}",
                                detail={"kind": kind, "wrong": n, "meaning": AUTO_RECHECK_MEANING}))
    return turned


def run_weekly(session: Any, *, now: datetime.datetime, apply: bool = False, size: int = WEEK_PICKS) -> dict[str, Any]:
    """끄기 판정 → 다시 확인 카드 올리기. ``apply`` 가 아니면 저장점째 되돌린다(쓰기 0). 수 · 종류 코드만."""
    room = max(0, RECHECK_PER_DAY - posted_today(session, now))
    outer = session.begin_nested()
    try:
        turned = turn_off_many(session, now)
        chosen = picks(session, now, size=min(size, room))
        made = 0
        for cand in chosen:
            made += int(_file(session, cand, now, reason=AUTO_RECHECK_MEANING, tag=AUTO_RECHECK_TAG))
        session.flush()
    finally:
        (outer.commit if apply else outer.rollback)()
    if apply:
        session.commit()
    return {"applied": bool(apply), "turned_off": turned, "picked": len(chosen), "made": made, "room": room}
