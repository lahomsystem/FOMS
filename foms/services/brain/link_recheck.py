"""11-13 연결 다시 보기 표본(설계 글 ``docs/specs/2026-11-29-brain-card-polish_SPEC.md`` 3단계 · 9절 질문 5 · 6) — 측정 계정이 11-13 에
대신 승인한 ⑥ 연결을 사람이 다시 보게 카드로 올린다. 관리자 스크립트 ``scripts/maintenance/brain_link_recheck.py`` 가 부른다.

- **고르는 법**: 측정 계정(:func:`.metrics.measure_ids`)이 :data:`RECHECK_DAY`(한국 날)에 승인했고 지금 살아 있는 ⑥ 연결(적용 ·
  공정 단계). 라홈 · 공통만(하우드 멈춤 — D317). 연결 수명 다시 보기 줄에 이미 든 연결은 뺀다(같은 연결을 두 번 묻지 않는다 —
  :func:`_in_life_rows`). 기본 30장 = 시작 글에 대상 이름이 **없는** 것 20 + 있는 것 10, 그 안에서 짝(:func:`pair_group`)마다
  고르게, 씨앗 값 고정(다시 돌려도 같은 표본). 한 짝 묶음에서 틀림이 :data:`WIDEN_AFTER` 넘으면 그 묶음 나머지도 올린다.
- **카드 꼴**: 그 연결의 빼기 제안 한 줄(``op`` ``link_remove`` · ``action`` :data:`.constants.RECHECK_ACTION` · 만든 이
  :data:`PROPOSER` · 근거 ``recheck_of:<그때 제안 번호>``). 주 상한 · 4주 닫힘 밖 · ⑥ · 사장님만 · 한꺼번에 안 됨 · 폰 승인 안 됨.
  정하기는 :mod:`.link_pick`(맞아요 · 옮기기 · 빼기).
- **하루 상한**: 그날(한국 날) 이미 올린 다시 보기 카드 수를 빼고 남은 만큼, 차례 값(:mod:`.card_rank`) 큰 것부터.
- **재는 것**(:func:`report`): 맞음 · 틀림 · 옮김 수와 윌슨 아래 끝(95%).
쓰기 · 내는 것은 수 · 코드뿐(글 · 이름 · 금액 없음). 커밋은 부르는 쪽 몫이다.
"""

from __future__ import annotations

import datetime
import math
import random
from dataclasses import dataclass
from typing import Any, Iterable, Optional, Sequence

from sqlalchemy import func, select, update

from foms.persistence.brain.models import BrainChange, BrainLink, BrainObject
from foms.services.brain.card_evidence import _names
from foms.services.brain.card_rank import rank, risk
from foms.services.brain.constants import (
    AUTO_RECHECK_TAG, BRAND_COMMON, CHANGE_APPLIED, CHANGE_EXPIRED, CHANGE_OPEN, GRADE_B, OP_LINK_ADD, OP_LINK_REMOVE, RECHECK_ACTION,
    RECHECK_PER_DAY, STATUS_ACTIVE,
)
from foms.services.brain.inbox_bins import BIN_RULES, card_bin, change_ends
from foms.services.brain.labels import norm
from foms.services.brain.proposals import _NOT_RUN, _insert
from foms.services.brain.reject_notes import decision_of
from foms.services.brain.store import LINK_FIELDS, is_current, kst_day, values_of
from models import SecurityLog

__all__ = ["KINDS", "PROPOSER", "RECHECK_DAY", "SAMPLE_SIZE", "candidates", "is_auto_card", "pair_group", "report",
           "run_recheck", "sample", "wilson_low", "withdraw"]

RECHECK_DAY = datetime.date(2026, 11, 13)
KINDS: tuple[str, ...] = ("applies_to", "at_step")
BRANDS: tuple[str, ...] = ("LAHOM", BRAND_COMMON)
SAMPLE_SIZE, NAMED, SEED, WIDEN_AFTER = 30, 10, 1113, 2
PROPOSER = "agent:brain_recheck"
REF = "recheck_of:"
REASON = "11월 13일에 Claude가 대리 승인한 연결입니다. 맞는 연결인지 다시 확인해 주세요."
_KST = datetime.timedelta(hours=9)


@dataclass(frozen=True)
class Candidate:
    """다시 볼 연결 하나(그때 제안 번호 · 연결 · 짝 묶음 · 시작 글에 이름 있음 · 차례 값)."""

    change_id: int
    kind: str
    from_key: str
    to_key: str
    group: str
    named: bool
    score: int


def pair_group(kind: str, from_type: Optional[str], to_type: Optional[str]) -> str:
    """짝 묶음 — 공정 단계 · 가격 규칙 → 옵션 · 가격 규칙 → 제품 라인 · 그 밖은 시작 유형."""
    if kind == "at_step":
        return "step"
    if from_type == "price_rule":
        return f"price_{to_type}"
    return str(from_type)


def _day_range(day: datetime.date) -> tuple[datetime.datetime, datetime.datetime]:
    start = datetime.datetime.combine(day, datetime.time()) - _KST
    return start, start + datetime.timedelta(days=1)


def _changed_after(versions: Sequence[Any], since: datetime.datetime, now_row: Any) -> bool:
    """이을 때 판(기록 시각이 연결 지금 판보다 늦지 않은 마지막 판)과 지금 판의 이름 · 글(띄어쓰기 뺀 꼴)이 다른가."""
    then = [v for v in versions if v.recorded_at <= since]
    if not then:
        return False
    old = then[-1]
    return norm(old.name) != norm(now_row.name) or norm(old.text) != norm(now_row.text)


def _in_life_rows(versions: dict[str, list[Any]], link: Any, start: Any, end: Any) -> bool:
    """연결 수명 다시 보기 줄에 들 연결인가(설계 글 2026-11-29 연결 수명 3.6 — 은퇴 · 이은 뒤 양 끝 이름 · 글 바뀜).

    TODO(link_life.recheck_rows): 다른 일꾼이 만드는 ``foms.services.brain.link_life.recheck_rows`` 가 들어오면 그 함수의 줄로
    바꾼다(합칠 때). 지금은 같은 규칙을 넓게 — 끝 쪽 글 바뀜도 뺀다(Q2 로 띄우지 않는 종류라도 두 번 묻지 않는 쪽)."""
    if start.status != STATUS_ACTIVE or end.status != STATUS_ACTIVE:
        return True
    return any(_changed_after(versions.get(row.item_key, []), link.recorded_at, row) for row in (start, end))


def _carded(session: Any) -> set[int]:
    """이미 다시 보기 카드를 만든 그때 제안 번호(열림 · 닫힘 모두)."""
    out = set()
    for evidence in session.execute(select(BrainChange.evidence).where(BrainChange.action == RECHECK_ACTION)).scalars():
        out.update(int(e[len(REF):]) for e in (evidence or []) if isinstance(e, str) and e.startswith(REF)
                   and e[len(REF):].isdigit())
    return out


def candidates(session: Any, *, measure: Iterable[int], day: datetime.date = RECHECK_DAY,
               today: Optional[datetime.date] = None) -> tuple[list[Candidate], dict[str, int]]:
    """다시 볼 연결 후보와 뺀 까닭 수(모듈 설명 — 아직 카드가 없는 것만)."""
    start, end = _day_range(day)
    rows = [r for r in session.scalars(select(BrainChange).where(
        BrainChange.status == CHANGE_APPLIED, BrainChange.op == OP_LINK_ADD, BrainChange.decided_by.in_(sorted(measure)),
        BrainChange.decided_at >= start, BrainChange.decided_at < end, BrainChange.link_kind.in_(KINDS)))
        if card_bin(r.op, r.item_type, r.fields, r.link_kind, **change_ends(r)) == BIN_RULES]
    keys = sorted({k for r in rows for k in (r.link_from, r.link_to)})
    objects = {o.item_key: o for o in session.scalars(select(BrainObject).where(
        is_current(BrainObject), BrainObject.item_key.in_(keys)))} if keys else {}
    versions: dict[str, list[Any]] = {}
    for v in session.execute(select(BrainObject.item_key, BrainObject.recorded_at, BrainObject.name, BrainObject.text)
                             .where(BrainObject.item_key.in_(keys)).order_by(BrainObject.version)) if keys else []:
        versions.setdefault(v.item_key, []).append(v)
    links = {(lk.kind, lk.from_key, lk.to_key): lk for lk in session.scalars(select(BrainLink).where(
        is_current(BrainLink), BrainLink.from_key.in_(keys)))} if keys else {}
    carded, skipped, out = _carded(session), {"gone": 0, "haud": 0, "life": 0, "carded": 0}, []
    for r in rows:
        link, a, b = links.get((r.link_kind, r.link_from, r.link_to)), objects.get(r.link_from), objects.get(r.link_to)
        code = ("carded" if r.id in carded else "gone" if link is None or a is None or b is None
                else "haud" if a.brand not in BRANDS or b.brand not in BRANDS
                else "life" if _in_life_rows(versions, link, a, b) else None)
        if code:
            skipped[code] += 1
            continue
        plain = norm(a.text)
        out.append(Candidate(int(r.id), r.link_kind, r.link_from, r.link_to, pair_group(r.link_kind, a.item_type, b.item_type),
                             any(n in plain for n in _names(b)), rank(a.usage_count, risk(a.item_type, r.link_kind, b.item_type))))
    return out, skipped


def sample(cands: Sequence[Candidate], *, size: int = SAMPLE_SIZE, named: int = NAMED, seed: int = SEED) -> list[Candidate]:
    """표본 — 이름 없는 것 ``size - named`` + 있는 것 ``named``, 그 안에서 짝 묶음마다 돌아가며(씨앗 값 고정)."""
    rng = random.Random(seed)
    out: list[Candidate] = []
    for flag, quota in ((False, size - named), (True, named)):
        groups: dict[str, list[Candidate]] = {}
        for cand in sorted(cands, key=lambda c: c.change_id):
            if cand.named == flag:
                groups.setdefault(cand.group, []).append(cand)
        order = sorted(groups)
        for name in order:
            rng.shuffle(groups[name])
        picked: list[Candidate] = []
        while len(picked) < quota and any(groups[name] for name in order):
            for name in order:
                if groups[name] and len(picked) < quota:
                    picked.append(groups[name].pop(0))
        out.extend(picked)
    return out


def is_auto_card(evidence: Any) -> bool:
    """'저절로 넣은 연결 한 주 다시 확인' 카드인가(:mod:`.auto_recheck` — 11-13 표본 재는 값에는 안 섞는다)."""
    return AUTO_RECHECK_TAG in (evidence or [])


def _wrong_groups(session: Any) -> set[str]:
    """틀림(빼기 · 옮기기)이 :data:`WIDEN_AFTER` 넘은 짝 묶음."""
    cards = [(k, t, e) for k, t, e, ev in session.execute(select(
        BrainChange.link_kind, BrainChange.item_type, BrainChange.link_to, BrainChange.evidence).where(
        BrainChange.action == RECHECK_ACTION, BrainChange.status == CHANGE_APPLIED)).all() if not is_auto_card(ev)]
    ends = dict(session.execute(select(BrainObject.item_key, BrainObject.item_type).where(
        is_current(BrainObject), BrainObject.item_key.in_(sorted({c.link_to for c in cards})))).all()) if cards else {}
    counts: dict[str, int] = {}
    for kind, from_type, to_key in cards:
        group = pair_group(kind, from_type, ends.get(to_key))
        counts[group] = counts.get(group, 0) + 1
    return {group for group, n in counts.items() if n > WIDEN_AFTER}


def posted_today(session: Any, now: datetime.datetime) -> int:
    """그날(한국 날) 이미 올린 다시 보기 카드 수."""
    start, _end = _day_range(kst_day(now))
    return int(session.execute(select(func.count(BrainChange.id)).where(
        BrainChange.action == RECHECK_ACTION, BrainChange.created_at >= start)).scalar() or 0)


def _file(session: Any, cand: Candidate, now: datetime.datetime, *, reason: str = REASON,
          tag: Optional[str] = None) -> bool:
    """카드 한 장(빼기 제안) — 연결이 사라졌거나 같은 연결 빼기 제안이 열려 있으면 만들지 않는다.

    ``reason`` · ``tag`` 는 저절로 넣은 연결 다시 확인(:mod:`.auto_recheck`)이 자기 까닭 글 · 표시를 넣는 자리."""
    link = session.scalars(select(BrainLink).where(is_current(BrainLink), BrainLink.kind == cand.kind,
                                                   BrainLink.from_key == cand.from_key, BrainLink.to_key == cand.to_key)).first()
    start = session.scalars(select(BrainObject).where(is_current(BrainObject), BrainObject.item_key == cand.from_key)).first()
    opened = session.execute(select(BrainChange.id).where(
        BrainChange.status == CHANGE_OPEN, BrainChange.op == OP_LINK_REMOVE, BrainChange.link_kind == cand.kind,
        BrainChange.link_from == cand.from_key, BrainChange.link_to == cand.to_key).limit(1)).first()
    if link is None or start is None or opened is not None:
        return False
    _insert(session, now=now, op=OP_LINK_REMOVE, item_key=cand.from_key, link_kind=cand.kind, link_from=cand.from_key,
            link_to=cand.to_key, brand=start.brand, layer=start.layer, item_type=start.item_type, base_version=link.version,
            fields={n: {"before": v, "after": None} for n, v in values_of(link, LINK_FIELDS).items() if v is not None},
            reason=reason, evidence=[f"{REF}{cand.change_id}", *([tag] if tag else [])], gates={"form": "pass", **_NOT_RUN}, grade=GRADE_B,
            proposed_by=PROPOSER, action=RECHECK_ACTION, allow_rejected=True)
    return True


def run_recheck(session: Any, *, now: datetime.datetime, measure: Iterable[int], apply: bool = False,
                max_per_day: int = RECHECK_PER_DAY, size: int = SAMPLE_SIZE, seed: int = SEED,
                day: datetime.date = RECHECK_DAY) -> dict[str, Any]:
    """표본(+ 틀림이 많은 묶음 나머지)을 하루 상한 안에서 카드로 올린다. ``apply`` 가 아니면 저장점째 되돌린다(쓰기 0). 수만."""
    cands, skipped = candidates(session, measure=measure, day=day)
    picked = sample(cands, size=size, named=min(NAMED, size), seed=seed)
    wide = _wrong_groups(session)
    extra = [c for c in cands if c.group in wide and c not in picked]
    queue = sorted([*picked, *extra], key=lambda c: (-c.score, c.change_id))
    room = max(0, max_per_day - posted_today(session, now))
    made = 0
    outer = session.begin_nested()
    try:
        for cand in queue[:room]:
            made += int(_file(session, cand, now))
    finally:
        (outer.commit if apply else outer.rollback)()
    if apply:
        session.commit()
    groups: dict[str, int] = {}
    for cand in picked:
        groups[cand.group] = groups.get(cand.group, 0) + 1
    return {"applied": bool(apply), "candidates": len(cands), "skipped": skipped, "sample": len(picked),
            "named": sum(1 for c in picked if c.named), "by_group": dict(sorted(groups.items())),
            "widened": sorted(wide), "queue": len(queue), "room": room, "made": made, "left": max(0, len(queue) - made)}


def withdraw(session: Any, *, now: datetime.datetime, apply: bool = False) -> dict[str, Any]:
    """열린 다시 보기 카드를 모두 '기간 끝남 · withdraw' 로 닫는다(되돌리기 — 8절). 수만."""
    ids = list(session.execute(select(BrainChange.id).where(
        BrainChange.action == RECHECK_ACTION, BrainChange.status == CHANGE_OPEN)).scalars())
    if apply and ids:
        session.execute(update(BrainChange).where(BrainChange.id.in_(ids)).values(
            status=CHANGE_EXPIRED, decided_at=now, decided_action="withdraw").execution_options(synchronize_session="fetch"))
        session.add(SecurityLog(user_id=None, action="BRAIN_WITHDRAW", target_type="brain_change", target_id=None,
                                timestamp=now, message=f"BRAIN_WITHDRAW count={len(ids)} action={RECHECK_ACTION}",
                                detail={"count": len(ids), "action": RECHECK_ACTION}))
        session.commit()
    return {"applied": bool(apply), "withdrawn": len(ids)}


def wilson_low(good: int, total: int, z: float = 1.96) -> Optional[float]:
    """윌슨 점수 구간 아래 끝(맞음 비율 — 30 가운데 0 틀림이면 약 0.886)."""
    if total <= 0:
        return None
    p = good / total
    centre = p + z * z / (2 * total)
    spread = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total))
    return round((centre - spread) / (1 + z * z / total), 3)


def report(session: Any) -> dict[str, Any]:
    """다시 보기 카드 결과 — 맞음 · 틀림(빼기) · 옮김 · 열림 · 거둠 수와 윌슨 아래 끝."""
    rows = [(s, a, g) for s, a, g, ev in session.execute(select(
        BrainChange.status, BrainChange.decided_action, BrainChange.gates, BrainChange.evidence).where(
        BrainChange.action == RECHECK_ACTION)).all() if not is_auto_card(ev)]
    keep = sum(1 for status, action, _g in rows if action == "recheck_keep")
    moved = sum(1 for status, _a, g in rows if status == CHANGE_APPLIED and decision_of(g).get("pick") == "other")
    dropped = sum(1 for status, _a, _g in rows if status == CHANGE_APPLIED) - moved
    decided = keep + moved + dropped
    return {"keep": keep, "drop": dropped, "other": moved, "open": sum(1 for s, _a, _g in rows if s == CHANGE_OPEN),
            "withdrawn": sum(1 for _s, a, _g in rows if a == "withdraw"), "decided": decided,
            "wilson_low": wilson_low(keep, decided)}
