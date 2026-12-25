"""사람이 미리 만든 잇기 계획(JSON)을 읽어, 이미 쌓인 지식끼리 한꺼번에 잇는다.

거르기와 넣기는 밤 이어 붙이기(`handoff_learning.link`)의 함수를 그대로 쓴다. 규칙을 여기에 따로 만들지 않는다.
1. 꼴: 두 키, 종류, 확신(high · mid), 까닭 한 줄이 맞는지 본다. 같은 줄이 또 나오면 repeat 로 버린다.
2. 시작 지식: 지금 판이 살아 있어야 한다. 없거나 은퇴했거나 기간이 끝났으면 source 로 버린다.
3. 대상: check_target 으로 거른다. 이미 이은 것과 열려 있는 같은 제안도 여기서 빠져, 다시 돌려도 겹치지 않는다.
4. 가름: 사람 근거 둘, auto_block 통과, 확신 high, '배운 것 바로 반영' 켬을 모두 갖추면 바로 넣고, 아니면 제안으로 올린다.
   이름이 글에 있는지는 계획의 glyph 값을 믿지 않고 코드가 다시 잰다.
5. 넣기: file_link 로 넣는다. 사람 근거가 둘이 안 되면 옮기기 묶음 제안으로만 올리고 바로 반영하지 않는다.

제안은 한 번에 max_ask 개까지 올리고 나머지는 ask_left 로 센다.
apply 가 거짓이면(기본) 저장점 안에서 똑같이 해 보고 모두 되돌리므로, 수는 같고 저장되는 것은 없다.
결과에는 수와 코드만 담는다. 버린 줄의 키는 show_dropped 일 때만 싣는다.
"""

from __future__ import annotations

import datetime
from typing import Any, Collection, Mapping, Optional, Sequence

from sqlalchemy import func, select

from foms.areas.assistant.service.channel_read import naive_utc
from foms.areas.assistant.service.handoff_learning.gates import AGENT, _store_code
from foms.areas.assistant.service.handoff_learning.link import (
    auto_block,
    check_target,
    file_link,
    glyph_matches,
    label_owners,
    why_reason,
)
from foms.areas.assistant.service.handoff_learning.link_born import source_evidence
from foms.areas.assistant.service.handoff_learning.run import auto_learn
from foms.areas.assistant.service.settings import read_settings
from foms.persistence.brain.models import BrainChange
from foms.services.brain.ai_gates import evidence_gate
from foms.services.brain.apply import AUTO_ACTION
from foms.services.brain.bundle_plan import cards_today
from foms.services.brain.card_rank import order_plan
from foms.services.brain.constants import OP_LINK_ADD, STATUS_ACTIVE
from foms.services.brain.errors import BrainError as BrainStoreError, BrainShapeError
from foms.services.brain.gates import FAIL
from foms.services.brain.inbox_bins import BIN_CONTENT, BIN_RULES, rule_link_change
from foms.services.brain.proposals import IMPORT_PROPOSER, Proposer, propose_link
from foms.services.brain.store import current_object, kst_day
from foms.areas.assistant.service.handoff_learning import link_prompt as lp

__all__ = ["LANES", "MAX_ASK", "REASON_HEAD", "SURE", "plan_lines", "run_backfill"]

#: 한 번에 올리는 수 상한(관리자 하루 몫) · 제안 까닭 글 머리(밤 붙이기 :data:`handoff_learning.link.REASON_HEAD` 와 구별).
MAX_ASK = 60
REASON_HEAD = "쌓인 지식 잇기(되채우기)"
SURE: tuple[str, ...] = ("high", "mid")
LANES: tuple[str, ...] = ("auto", "ask")

#: 사람 근거 둘이 없는 줄의 올린 까닭(``ask_why``) · 옮기기 묶음으로 넣었을 때 넣는 길 결과 코드.
NO_EVIDENCE, OWNER_ASK = "no_evidence", "owner_ask"
_PROPOSER = Proposer.agent_named(AGENT).name


class _Trial:
    """미리 돌려 보기 세션 — 넣는 길의 커밋은 안쪽 저장점 풀기, 되돌리기는 그 저장점까지만. 바깥 저장점은 끝(:meth:`close`)에
    트랜잭션째 되돌린다(쓰기 0). 나머지는 진짜 세션에 그대로 넘긴다."""

    def __init__(self, session: Any) -> None:
        self._session = session
        self._outer = session.begin_nested()  # 안쪽 저장점 풀기가 트랜잭션을 끝내지 않게(SQLite 는 첫 저장점이 곧 트랜잭션)
        self._point = session.begin_nested()

    def __getattr__(self, name: str) -> Any:
        return getattr(self._session, name)

    def commit(self) -> None:
        self._point.commit()
        self._point = self._session.begin_nested()

    def rollback(self) -> None:
        self._point.rollback()
        self._point = self._session.begin_nested()

    def close(self) -> None:
        self._session.rollback()


def plan_lines(plans: Sequence[Any]) -> tuple[list[Any], dict[str, int]]:
    """계획 묶음들 → 잇기 줄(차례 그대로 이어 붙임) · 계획 수(묶음 · 줄 · 같은 내용 · 어긋남).

    Raises:
        BrainShapeError: 묶음이 JSON 객체가 아니거나 ``links`` 가 목록이 아니다(글은 싣지 않는다).
    """
    lines: list[Any] = []
    counts = {"files": 0, "links": 0, "same": 0, "clash": 0}
    for plan in plans:
        if not isinstance(plan, Mapping) or not isinstance(plan.get("links", []), list):
            raise BrainShapeError(["plan: links 목록이 있는 JSON 객체여야 한다"])
        links = plan.get("links") or []
        counts["files"] += 1
        counts["links"] += len(links)
        for name in ("same", "clash"):
            counts[name] += len(plan[name]) if isinstance(plan.get(name), list) else 0
        lines.extend(links)
    return lines, counts


def _shape(line: Any) -> tuple[Optional[str], Optional[tuple[str, str, str]], Optional[str], Optional[str]]:
    """꼴(모듈 설명 1) → (버린 까닭, (시작, 종류, 대상), 확신, 제안 까닭 글)."""
    if not isinstance(line, Mapping):
        return "form", None, None, None
    start, kind, to = (line[k].strip() if isinstance(line.get(k), str) else "" for k in ("from", "kind", "to"))
    if not start or not to or kind not in lp.KINDS or line.get("sure") not in SURE:
        return "form", None, None, None
    code, reason = why_reason(line.get("why"), REASON_HEAD)
    return code, (start, kind, to), str(line["sure"]), reason


def _alive(source: Any, today: datetime.date) -> bool:
    """시작 항목 지금 판이 살아 있나(은퇴 · 기간 끝남이 아님)."""
    return source is not None and source.status == STATUS_ACTIVE and (source.valid_to is None or source.valid_to >= today)


def _held(kind: str, source: Any, target: Any, *, sure: str, found: dict[str, bool], to: str, auto: Any,
          evidence: Sequence[str]) -> Optional[str]:
    """바로 넣는 조건(모듈 설명 4)에서 처음 빠진 것 — 다 맞으면 ``None``. 사람 근거 둘이 없으면 늘 ``no_evidence``."""
    if evidence_gate(evidence) == FAIL:
        return NO_EVIDENCE
    blocked = auto_block(kind, source, target, matched=to in found, unique=found.get(to, False))
    if blocked is not None:
        return blocked
    if sure != "high":
        return "mid"
    return "auto_off" if auto is None else None


def _owner_link(session: Any, source: Any, kind: str, to: str, *, reason: str, evidence: Sequence[str],
                now: datetime.datetime) -> str:
    """사람 근거 둘이 없는 시작 지식의 잇기 — 옮기기 묶음 제안으로 넣는다(모듈 설명 5 — 반영하지 않는다). 안마다 커밋한다.
    넣었으면 ``owner_ask``, 제안 길이 막으면 그 까닭 코드."""
    try:
        propose_link(session, op=OP_LINK_ADD, kind=kind, from_key=source.item_key, to_key=to, reason=reason,
                     proposer=IMPORT_PROPOSER, evidence=list(evidence), now=naive_utc(now))
        session.commit()
    except BrainStoreError as exc:  # 꼴 · 바깥 자리 · 거절된 같은 안 — 넣지 않고 센다
        session.rollback()
        return _store_code(exc)
    return OWNER_ASK


class _Tally:
    """수 모음(글 · 이름 없음 — 키는 ``show_dropped`` 일 때 버린 줄만)."""

    def __init__(self, show_dropped: bool) -> None:
        self.show = show_dropped
        self.by_kind: dict[str, dict[str, int]] = {}
        self.by_source_type: dict[str, dict[str, int]] = {}
        self.ask_why: dict[str, int] = {}
        self.ask_bins = {BIN_RULES: 0, BIN_CONTENT: 0}
        self.dropped: dict[str, int] = {}
        self.dropped_keys: list[dict[str, Any]] = []
        self.glyph_fixed = {"plan_yes_code_no": 0, "plan_no_code_yes": 0}
        self.only_held = {"auto": 0, "ask": 0}
        self.ask_left = 0
        self.ends: dict[str, dict[str, int]] = {"from": {}, "to": {}}

    @property
    def asks(self) -> int:
        return sum(self.ask_bins.values())

    def drop(self, code: str, number: int, triple: Optional[tuple[str, str, str]]) -> None:
        self.dropped[code] = self.dropped.get(code, 0) + 1
        if self.show:
            keys = dict(zip(("from", "kind", "to"), triple)) if triple is not None else {}
            self.dropped_keys.append({"n": number, "code": code, **keys})

    def glyph(self, said: Any, found: bool) -> None:
        if said is True and not found:
            self.glyph_fixed["plan_yes_code_no"] += 1
        elif said is not True and found:
            self.glyph_fixed["plan_no_code_yes"] += 1

    def filed(self, code: str, number: int, triple: tuple[str, str, str], source: Any, held: Optional[str]) -> None:
        """넣는 길 결과 — 바로 · 올림(바로 반영이 막혀 열린 채 남은 것 · 옮기기 묶음으로 올린 것도 올림)이 아니면 버린 까닭."""
        if code not in ("auto", "proposed", "auto_blocked", OWNER_ASK):
            self.drop(code, number, triple)
            return
        start, kind, to = triple
        lane = "auto" if code == "auto" else "ask"
        for table, name in ((self.by_kind, kind), (self.by_source_type, source.item_type)):
            row = table.setdefault(name, {"auto": 0, "ask": 0})
            row[lane] += 1
        for end, key in (("from", start), ("to", to)):
            self.ends[end][key] = self.ends[end].get(key, 0) + 1
        if lane == "ask":
            why = "auto_blocked" if code == "auto_blocked" else str(held)
            self.ask_why[why] = self.ask_why.get(why, 0) + 1
            proposer = IMPORT_PROPOSER.name if code == OWNER_ASK else _PROPOSER
            rules = rule_link_change(OP_LINK_ADD, kind, proposed_by=proposer, link_to=to)
            self.ask_bins[BIN_RULES if rules else BIN_CONTENT] += 1

    def summary(self) -> dict[str, Any]:
        totals = {lane: sum(row[lane] for row in self.by_kind.values()) for lane in LANES}
        out: dict[str, Any] = {
            "auto_total": totals["auto"], "ask_total": totals["ask"], "dropped_total": sum(self.dropped.values()),
            "by_kind": dict(sorted(self.by_kind.items())), "by_source_type": dict(sorted(self.by_source_type.items())),
            "ask_bins": self.ask_bins, "ask_why": dict(sorted(self.ask_why.items())), "ask_left": self.ask_left,
            "only_held": self.only_held, "dropped": dict(sorted(self.dropped.items())), "glyph_fixed": self.glyph_fixed,
            "most_on_one": {end: max(counts.values(), default=0) for end, counts in self.ends.items()},
        }
        if self.show:
            out["dropped_keys"] = self.dropped_keys
        return out


def _run(session: Any, picked: Sequence[Any], *, now: datetime.datetime, only: Optional[str], max_ask: int,
         tally: _Tally) -> None:
    """줄마다 꼴 → 시작 → 대상 거르기 → 가름 → 넣기(모듈 설명 1 ~ 5)."""
    today = kst_day(naive_utc(now))
    auto = auto_learn(session, read_settings(session, log=False))
    owners = label_owners(session, today)
    matches: dict[str, dict[str, bool]] = {}
    evidence: dict[str, list[str]] = {}
    seen: set[tuple[str, str, str]] = set()
    for number, line in enumerate(picked, start=1):
        code, triple, sure, reason = _shape(line)
        if code is None and triple in seen:
            code = "repeat"
        if code is not None or triple is None:
            tally.drop(code or "form", number, triple)
            continue
        seen.add(triple)
        start, kind, to = triple
        source = current_object(session, start)
        if not _alive(source, today):
            tally.drop("source", number, triple)
            continue
        code, target = check_target(session, source, kind, to, today)
        if code is not None:
            tally.drop(code, number, triple)
            continue
        if start not in matches:  # 계획의 glyph 는 믿지 않는다 — 시작 항목 글에서 코드가 다시 잰다
            matches[start] = glyph_matches(source.text, start, owners)
            evidence.update(source_evidence(session, [source]))
        tally.glyph(line.get("glyph"), to in matches[start])
        held = _held(kind, source, target, sure=str(sure), found=matches[start], to=to, auto=auto,
                     evidence=evidence[start])
        lane = "auto" if held is None else "ask"
        if only is not None and lane != only:
            tally.only_held[lane] += 1
            continue
        if lane == "ask" and tally.asks >= max_ask:
            tally.ask_left += 1
            continue
        if held == NO_EVIDENCE:
            done = _owner_link(session, source, kind, to, reason=str(reason), evidence=evidence[start], now=now)
        else:
            done = file_link(session, source, kind, to, reason=str(reason), evidence=evidence[start], auto=auto,
                             now=now, wanted_auto=held is None)
        tally.filed(done, number, triple, source, held)


def asked_today(session: Any, now: datetime.datetime) -> int:
    """그날(한국 날) 되채우기가 관리자께 올린 카드 수(바로 넣은 것은 뺀다 — 까닭 글 머리로 가른다)."""
    start = datetime.datetime.combine(kst_day(naive_utc(now)), datetime.time()) - datetime.timedelta(hours=9)
    return int(session.execute(select(func.count(BrainChange.id)).where(
        BrainChange.reason.like(REASON_HEAD + "%"), BrainChange.created_at >= start,
        func.coalesce(BrainChange.decided_action, "") != AUTO_ACTION)).scalar() or 0)


def run_backfill(session: Any, plans: Sequence[Any], *, now: datetime.datetime, apply: bool = False,
                 only: Optional[str] = None, limit: Optional[int] = None, kinds: Optional[Collection[str]] = None,
                 max_ask: int = MAX_ASK, show_dropped: bool = False,
                 max_per_day: Optional[int] = None) -> dict[str, Any]:
    """잇기 계획을 넣는다(모듈 설명). ``apply`` 가 아니면 저장점 안에서 같은 일을 하고 되돌린다(쓰기 0).

    Args:
        plans: 읽은 계획 묶음들(차례대로 이어 붙인다).
        now: 지금 시각(시간대 있는 값).
        only: ``auto`` · ``ask`` 면 그쪽만 넣는다(다른 쪽은 ``only_held`` 로 센다).
        limit: 앞 N 줄만(``kinds`` 로 고른 뒤).
        kinds: 이 종류만(나머지는 ``kinds_skipped`` 로 센다).
        max_ask: 한 번에 올리는 수 상한 — 넘는 것은 ``ask_left``.
        show_dropped: 버린 줄의 차례 · 키 · 까닭을 싣는다(글 없음).
        max_per_day: 그날(한국 날) 관리자께 올리는 카드 상한(설계 글 카드 다듬기 2단계 6 — 하루 20장 가운데 되채우기
            몫). 주면 그날 이미 올린 수(:func:`asked_today`)를 빼고 ``max_ask`` 와 작은 쪽을 쓰고, 줄은 차례 값(쓰임 × 위험 —
            :func:`foms.services.brain.card_rank.order_plan`) 큰 것부터 본다.

    Returns:
        수 · 코드만(모듈 설명).

    Raises:
        BrainShapeError: 계획 묶음 꼴 · ``only`` · ``limit`` · ``max_ask`` 값이 틀렸다.
    """
    problems = [*(["only: auto 또는 ask"] if only not in (None, *LANES) else []),
                *(["limit: 1 이상"] if limit is not None and limit < 1 else []),
                *(["max_ask: 0 이상"] if max_ask < 0 else []),
                *(["max_per_day: 0 이상"] if max_per_day is not None and max_per_day < 0 else [])]
    if problems:
        raise BrainShapeError(problems)
    lines, plan = plan_lines(plans)
    wanted = [line for line in lines if not kinds or (isinstance(line, Mapping) and line.get("kind") in kinds)]
    picked = wanted[:limit] if limit is not None else wanted
    if max_per_day is not None:  # 하루 상한 — 차례 값 큰 줄부터 남은 자리만큼
        used = asked_today(session, now) + cards_today(session, naive_utc(now))  # 능력 질문 정리 카드와 하루 몫을 나눔
        max_ask = min(max_ask, max(0, max_per_day - used))
        picked = order_plan(session, picked)
    tally = _Tally(show_dropped)
    work = session if apply else _Trial(session)
    try:
        _run(work, picked, now=now, only=only, max_ask=max_ask, tally=tally)
    finally:
        if not apply:
            work.close()
    return {"applied": bool(apply), "plan": plan, "kinds_skipped": len(lines) - len(wanted), "picked": len(picked),
            "max_ask": max_ask, **tally.summary()}
