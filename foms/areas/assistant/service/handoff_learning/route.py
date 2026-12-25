"""AI 가 상담에서 뽑은 사실 · 정책 안을 검사하고, 놓을 자리 판정을 받아 회사 지식에 넣는다. 넣은 안마다 커밋한다.

순서: 검사(`handoff_learning.gates`) → 바로 고침 → 놓을 자리 판정(`handoff_learning.place`) → 되풀이 문턱 → 제안.
- 바로 고침: 지금 지식과 다른 답을 서로 다른 손님 둘 이상이 들었으면 판정 없이 고친다. 관리자가 정한 지식은 바로 고치지 않는다.
- same · decided · not_rule 은 넣지 않는다. 판정을 받지 못하면 지식으로도 카드로도 올리지 않는다.
- adds: 그 지식 끝에 문장만 붙인다. 고칠 수 없는 지식이거나 붙인 글이 너무 길거나 문장이 검사에 걸리면 새 지식으로 넣는다.
  유형 때문에만 고칠 수 없는 지식이면 사람이 승인할 고침 제안을 올린다(`handoff_learning.propose`).
- contradicts: 어긋나는 두 구절을 첫 줄에 적은 엇갈림 카드를 올린다. 상담 한 곳에서만 들은 말이어도 올린다.
- 되풀이 문턱: adds · new 는 상담 MIN_CHATS 곳 이상에서 들은 말만 넣는다. 모자라면 기다리는 말(`handoff_learning.held`)로 모은다.
  repeat 이면 기다리는 말에 근거를 합치고, 문턱을 넘으면 지금 지식을 기준으로 한 번 더 판정받아 넣는다.
- 고치는 글이 지금 글을 그대로 품고 있으면 판정자가 고른 더할 문장만 쓴다. 통째로 넣으면 같은 말이 또 생긴다.
- 뜻 찾기 벡터: 바로 반영한 지식은 끝에 벡터를 만들어, 같은 밤 다음 바퀴가 뜻으로 찾게 한다. 실패해도 배우기는 이어 간다.
"""

from __future__ import annotations

import dataclasses
import datetime
import logging
from typing import Any, Callable, Optional, Sequence

from sqlalchemy.exc import SQLAlchemyError

from foms.areas.assistant.service.case.memory import text_similarity
from foms.areas.assistant.service.channel_read import naive_utc
from foms.areas.assistant.service.handoff_learning.gates import (
    AGENT,
    CARD_PREFIX,
    CLASH_HEAD,
    DUP_SIMILARITY,
    MAX_FILED,
    MAX_TEXT,
    SAME_SIMILARITY,
    _card_rows,
    _check,
    _duplicate,
    _filer,
    _fix_text,
    _numbers_ok,
    _replies,
    _sources,
    _store_code,
    _try_card,
    apply_now,
    close_cards,
    seen_proposals,
)
from foms.areas.assistant.service.handoff_learning.owner import OWNER_REDO, auto_unless_owner, owner_decided
from foms.areas.assistant.service.handoff_learning.place import (
    ADDS,
    CONTRADICTS,
    DECIDED,
    NEW,
    NOT_RULE,
    Placement,
    REPEAT,
    SAME,
    UNAVAILABLE,
    UNKNOWN,
    learned_vector,
    place,
)
from foms.areas.assistant.service.handoff_learning.prompt import DIFFERS, REASON_WORDS, updatable, whole_shown
from foms.areas.assistant.service.handoff_learning.propose import PROPOSED, Proposal, human_only, propose_added
from foms.areas.assistant.service.send.reply import SEND_BRAND
from foms.services.brain.apply import AutoLearn
from foms.services.brain.chat_settings import read_chat_settings
from foms.services.brain.constants import CHANGE_OPEN, STATUS_ACTIVE
from foms.services.brain.embed_sources import embed_items
from foms.services.brain.embeddings import EmbedUnavailable
from foms.services.brain.errors import BrainError as BrainStoreError
from foms.services.brain.gates import FAIL, text_gates
from foms.services.brain.proposals import Proposer
from foms.services.brain.store import current_object
from foms.areas.assistant.service.handoff_learning import held

logger = logging.getLogger("foms.services.cs_agent.handoff_learning_route")
__all__ = ["DROPPED", "Said", "after_filed", "clash_line", "file_proposals"]

#: 넣지 않는 판정 답 → 까닭 코드.
DROPPED: dict[str, str] = {SAME: "same", DECIDED: "decided_before", NOT_RULE: "not_rule",
                           UNAVAILABLE: "place_unavailable", UNKNOWN: "place_unknown"}
SKIP = ("conflict",)  # 판정으로 넣는 안 — 공용 부딪침 관문은 결과만 적는다(같은 일을 판정자가 했다)
UPDATE = "update"
POINTING = (DIFFERS, UPDATE)  # 두뇌가 짚은 항목을 대상으로 판정하는 동작
_GONE = (SAME, DECIDED, NOT_RULE)  # 다시 물은 답이 이것이면 기다리는 말을 버린다

#: (막힌 까닭 코드, 넣는 함수, 넣으면 닫을 앞 카드 id, 넣으면 셀 이름, 넣으면 올림으로 적을 기다리는 말 번호).
Placed = tuple[Optional[str], Optional[Callable[[], Any]], list[int], Optional[str], Optional[int]]


@dataclasses.dataclass(frozen=True)
class Said:
    """안의 근거 — 차례 id · 상담 id · 넘긴 까닭 말 · 두뇌가 적은 까닭 · 같은 말을 들은 서로 다른 손님 수(다른 말은 두뇌가 같은
    말이라고 고른 앞 엇갈림 카드의 상담도 센다 — 되풀이 문턱이 본다)."""

    ids: tuple[int, ...]
    chats: frozenset[str]
    reasons: tuple[str, ...]
    why: str
    heard: int


def _reason(chats: int, said: Said, *, waited: bool = False) -> str:
    """제안 까닭 글(500자 안) — 근거 상담 수 · 넘긴 까닭 · 두뇌가 적은 까닭(``waited`` = 기다리던 말을 올림)."""
    more = " · 기다리던 말" if waited else ""
    return f"넘긴 상담 배우기 · 근거 상담 {chats}곳{more} · 넘긴 까닭 {' · '.join(said.reasons)} — {said.why}"[:500]


def _similar_cards(session: Any, text: str) -> list[int]:
    """같은 말을 담은 열린 엇갈림 카드 id — 다른 말이 지식이 되면 합쳐 닫는다."""
    return [row[0] for row in _card_rows(session) if text_similarity(text, row[3]) >= DUP_SIMILARITY]


def _adds(session: Any, raw: dict[str, Any], card: dict[str, Any], verdict: Placement, *, known: str,
          replies: dict[str, list[str]], approved: Sequence[str]) -> Optional[tuple[Optional[str], Any]]:
    """``adds`` — 붙일 수 있으면 (막힌 까닭, 고치기 넣는 함수), 유형만 못 고치는 대상이면 고침 제안
    (:class:`handoff_learning.propose.Proposal`), 그 밖에 붙일 수 없으면(모듈 설명) ``None``(새 지식으로)."""
    target = current_object(session, verdict.target)
    if target is None or not updatable(target) or not whole_shown(target):  # 유형만 못 고치면 고침 제안(사람 승인), 그 밖은 None
        return propose_added(session, target, card, verdict.added, known=known, replies=replies)
    joined = f"{(target.text or '').rstrip()} {verdict.added}"
    allowed = f"{known}\n{target.text or ''}"  # 지금 그 항목 글의 숫자는 이미 지식이다
    gates = text_gates([verdict.added], "")
    if len(joined) > MAX_TEXT or FAIL in (gates["mask"], gates["hanja"]) or not _numbers_ok([verdict.added], allowed, replies):
        return None
    common = card["common"]
    reason = common["reason"].replace("넘긴 상담 배우기 · ", "넘긴 상담 배우기 · 지금 지식에 더함 · ", 1)[:500]
    return _filer(session, {**raw, "op": UPDATE, "key": target.item_key}, **{
        **card, "text": joined, "common": {**common, "reason": reason, "known": f"{common['known']}\n{target.text or ''}"}},
        approved=approved, skip_gates=SKIP)


def clash_line(verdict: Placement) -> str:
    """엇갈림 카드 글 첫 줄 — 판정자가 낸 어긋나는 두 구절(:data:`handoff_learning.gates.CLASH_HEAD`)."""
    return f"{CLASH_HEAD}회사 지식 「{verdict.clash[0]}」 ↔ 직원 「{verdict.clash[1]}」"


def _settle(session: Any, verdict: Placement, said: Said, *, raw: dict[str, Any], card: dict[str, Any],
            replies: dict[str, list[str]], known: str, approved: Sequence[str], pointing: bool,
            vector: Optional[list[float]], wraps: bool = False, done_as: Optional[str] = None) -> Placed:
    """판정 답(``repeat`` 밖)대로 — 넣지 않음 · 카드 · 기다리는 말(한 상담뿐) · 더함 · 새 지식(모듈 설명). ``done_as`` 는 넣으면 셀
    이름을 바꾼다(기다리던 말을 올림). ``wraps`` 는 고치기 글이 짚은 항목의 지금 글을 품는다는 뜻 — 그 글을 통째로 기다리는 말 · 새
    항목으로 쓰면 같은 말이 또 생기니 판정자가 고른 더한 문장만 쓴다(더한 문장이 없으면 넣지 않는다 — ``place_unknown``)."""
    if verdict.verdict in DROPPED:
        return DROPPED[verdict.verdict], None, [], None, None
    if verdict.verdict == CONTRADICTS:
        return _try_card(session, verdict.target, {**card, "clash": clash_line(verdict)}), None, [], None, None
    title, text = card["title"], card["text"]
    if wraps:
        if verdict.verdict != ADDS or not verdict.added:
            return DROPPED[UNKNOWN], None, [], None, None
        text = verdict.added
        card = {**card, "text": text}
    numbers = _numbers_ok([title, text], known, replies)  # 다른 말은 숫자 관문을 여기서 처음 본다(새로 만들기는 이미 지났다)
    if said.heard < held.MIN_CHATS:  # 되풀이 문턱 — 한 상담에서만 들은 말은 넣지 않고 기다린다
        if not numbers:
            return "numbers", None, [], None, None
        held.hold(session, brand=SEND_BRAND, title=title, text=text, chats=said.chats, turns=said.ids,
                  evidence=card["common"]["evidence"], now=card["now"], vector=vector,
                  item=verdict.target if verdict.verdict == ADDS else None)
        session.commit()
        return "held", None, [], None, None
    merged = _similar_cards(session, text) if pointing else []
    if verdict.verdict == ADDS:
        added = _adds(session, raw, card, verdict, known=known, replies=replies, approved=approved)
        if added is not None:  # 고침 제안 갈래(:class:`handoff_learning.propose.Proposal`)는 따로 센다
            return added[0], added[1], merged, PROPOSED if isinstance(added, Proposal) else done_as or "placed_added", None
    if not numbers:
        return "numbers", None, [], None, None
    code, make = _filer(session, {**raw, "op": "create"}, **card, approved=approved, skip_gates=SKIP)
    return code, make, merged, done_as or "placed_new", None


def _repeat(session: Any, verdict: Placement, said: Said, *, pointed: str, cfg: Any, client: Any,
            **ctx: Any) -> Placed:
    """``repeat`` — 기다리는 말과 같은 말(모듈 설명 '되풀이 문턱'). 근거를 합치고, 상담이 두 곳 이상이 되면 지금 지식 기준으로
    한 번 더 물어 넣는다."""
    card = ctx["card"]
    row = held.held_row(session, verdict.target)
    if row is None:  # 판정 사이에 올라감 · 버려짐 — 꼴이 틀린 답처럼
        return DROPPED[UNKNOWN], None, [], None, None
    held.add_turns(row, chats=said.chats, turns=said.ids, evidence=card["common"]["evidence"], now=card["now"],
                   item=pointed or None)
    session.commit()
    chats = frozenset(row.chat_ids)
    if max(len(chats), said.heard) < held.MIN_CHATS:  # 같은 상담의 되풀이 — 근거만 더하고 기다린다
        return "held", None, [], None, None
    both = Said(tuple(row.turn_ids), chats, said.reasons, said.why, max(len(chats), said.heard))
    common = {**card["common"], "evidence": [e for e in row.evidence if not str(e).startswith(held.ITEM_PREFIX)], "reason": _reason(len(chats), said, waited=True)}
    again = place(session, key=pointed or None, title=card["title"], text=card["text"], cfg=cfg, now=card["now"],
                  client=client, vector=ctx["vector"])  # 기다리는 말 없이 — 지금 지식 기준으로만
    session.commit()
    out = _settle(session, again, both, **{**ctx, "card": {**card, "common": common}}, done_as="promoted")
    if out[1] is not None:  # 넣기가 되면 부르는 쪽이 올림으로 적는다
        return (*out[:4], row.id)
    if again.verdict in _GONE or out[0] == "conflict_card":  # 판정을 못 함 · 관문에 막힘은 기다린 채(다음 되풀이에 다시)
        held.finish(session, row, held.DROPPED if again.verdict in _GONE else held.PROMOTED)
        session.commit()
    return out


def _flat(text: Optional[str]) -> str:
    """빈칸을 하나로 줄인 글(같음 · 품음 견주기)."""
    return " ".join((text or "").split())


def _is_same(raw: dict[str, Any], target: Any, text: str, approved: Sequence[str]) -> bool:
    """같음 관문 — 고치기 글은 지금 글을 품으니 짚은 항목 글과 똑같을 때만(예전 :func:`._filer` 와 같다), 그 밖은 반영된 지식
    글과 :data:`handoff_learning.gates.SAME_SIMILARITY` 이상 비슷하면."""
    if raw.get("op") == UPDATE:
        return _flat(target.text) == _flat(text)
    return any(text_similarity(text, one) >= SAME_SIMILARITY for one in approved)


def _placed(session: Any, raw: dict[str, Any], card: dict[str, Any], *, said: Said, replies: dict[str, list[str]],
            known: str, approved: Sequence[str], cfg: Any, client: Any) -> Placed:
    """놓을 자리 판정(모듈 설명) → :data:`Placed`."""
    title, text, now = card["title"], card["text"], card["now"]
    pointing = raw.get("op") in POINTING
    pointed = raw["key"].strip() if pointing and isinstance(raw.get("key"), str) else ""
    target = current_object(session, pointed) if pointed else None
    if pointing and (target is None or target.status != STATUS_ACTIVE):  # 무엇과 다른지 · 무엇을 고칠지 모르는 안은 넣지 않는다
        return "target", None, [], None, None
    # 짚은 안은 겹침을 엇갈림 카드를 빼고 본다(카드에 담긴 말이 지식이 되면 그 카드를 합쳐 닫는다)
    seen = [s for s in card["seen"] if not str(s[1] or "").startswith(CARD_PREFIX)] if pointing else card["seen"]
    if _is_same(raw, target, text, approved):
        return "same", None, [], None, None
    dup = _duplicate(text, seen)
    if dup is not None:
        return dup, None, [], None, None
    vector = learned_vector(session, title=title, text=text, now=now)
    waiting = held.near(session, brand=SEND_BRAND, text=text, vector=vector, item=pointed or None)
    verdict = place(session, key=pointed or None, title=title, text=text, cfg=cfg, now=now, client=client, vector=vector,
                    held=waiting)
    session.commit()  # 판정자 부르기가 연 트랜잭션을 닫는다
    wraps = raw.get("op") == UPDATE and bool(_flat(target.text)) and _flat(target.text) in _flat(text)
    if verdict.verdict in (ADDS, NEW) and not wraps and said.heard < held.MIN_CHATS:  # 판정자가 놓친 되풀이
        again = held.twin(session, waiting, text, said.chats)
        verdict = verdict if again is None else Placement(REPEAT, again, why=verdict.why)
    ctx = dict(raw=raw, card={**card, "seen": seen}, replies=replies, known=known, approved=approved, pointing=pointing,
               vector=vector, wraps=wraps)
    if verdict.verdict == REPEAT:
        return _repeat(session, verdict, said, pointed=pointed, cfg=cfg, client=client, **ctx)
    return _settle(session, verdict, said, **ctx)


def after_filed(session: Any, change: Any, *, waited: Optional[int], merged: Sequence[int], auto: Optional[AutoLearn],
                now: datetime.datetime) -> Optional[str]:
    """넣은 안(커밋됨) 뒤 — 올린 기다리는 말 끝내기 · 바로 반영 · 같은 말을 모아 둔 앞 카드 닫기(반영됐을 때만). 바로 반영했으면
    ``applied``, 막혔으면 ``auto_blocked``, 바로 반영이 꺼져 있으면 ``None``. 카드 닫기는 부르는 쪽이 커밋한다."""
    row = held.held_row(session, held.held_key(waited)) if waited is not None else None
    if row is not None:  # 기다리던 말이 지식(제안)으로 올라갔다
        held.finish(session, row, held.PROMOTED)
        session.commit()
    auto = None if human_only(change) else auto  # 사실 · 정책 밖 유형의 고침 제안은 사람이 승인한다
    extra = "applied" if auto is not None else None
    extra = apply_now(session, change, auto, now) or extra
    if extra == "applied":  # 같은 말을 모아 둔 앞 카드는 이 고침 · 새 지식 · 더함에 합쳐졌다
        close_cards(session, merged, now)
    return extra


def _embed_applied(session: Any, keys: Sequence[str], now: datetime.datetime) -> None:
    """바로 반영한 항목의 뜻 찾기 벡터(모듈 설명) — 꺼짐 · 상한 · 실패면 넣지 않고 배우기는 계속(수 · 코드만 적는다)."""
    if not keys:
        return
    try:
        embed_items(session, keys, cfg=read_chat_settings(session), now=now)
    except (EmbedUnavailable, SQLAlchemyError) as exc:
        session.rollback()
        logger.warning("[CS 넘김 학습] 바로 반영한 항목 %d개의 뜻 찾기 벡터를 못 넣음 code=%s", len(keys),
                       getattr(exc, "code", type(exc).__name__))


@dataclasses.dataclass
class _Filing:
    """한 번 넣기 — 안마다 똑같이 쓰는 재료와 안을 넣으며 쌓이는 것."""

    session: Any
    by_id: dict[int, dict[str, Any]]
    now: datetime.datetime
    known: str
    approved: Sequence[str]
    auto: Optional[AutoLearn]
    cfg: Any
    client: Any
    seen: list[Any]
    counts: dict[str, int] = dataclasses.field(default_factory=lambda: {"filed": 0})
    applied: list[str] = dataclasses.field(default_factory=list)  # 바로 반영한 항목 키
    stopped: set[int] = dataclasses.field(default_factory=set)  # 관리자가 정한 지식이라 사람 없는 길을 멈춘 안 번호

    def count(self, name: str) -> None:
        """결과 하나를 센다."""
        self.counts[name] = self.counts.get(name, 0) + 1

    def remember(self, card: dict[str, Any]) -> None:
        """넣은 안을 겹침 관문이 보게 한다 — 한 번에 비슷한 안 둘이 들어가지 않게."""
        self.seen = [(CHANGE_OPEN, None, card["title"], card["text"]), *self.seen]


@dataclasses.dataclass(frozen=True)
class _Plan:
    """안 하나를 어떻게 할지 — ``make`` 가 있으면 넣고, 없으면 ``code`` 로 센다(나머지 칸은 :data:`Placed` 와 같다)."""

    code: Optional[str] = None
    make: Optional[Callable[[], Any]] = None
    merged: Sequence[int] = ()
    done: Optional[str] = None
    waited: Optional[int] = None
    fix: bool = False  # 바로 고침 — 관문에 막히면 엇갈림 카드로 올린다
    card: dict[str, Any] = dataclasses.field(default_factory=dict)


def _said_and_card(run: _Filing, number: int, title: str, text: str, why: str, ids: Sequence[int],
                   ) -> tuple[Said, dict[str, Any]]:
    """관문을 지난 안 → (근거, 넣는 길이 함께 쓰는 안 꾸러미)."""
    by_id = run.by_id
    chats = frozenset(str(by_id[i]["chat_id"]) for i in ids)
    said = Said(tuple(ids), chats, tuple(sorted({REASON_WORDS.get(by_id[i]["reason"], "그 밖") for i in ids})),
                why, len(chats))
    allowed = "\n".join([run.known, *(by_id[i]["reply"] or "" for i in ids)])
    common = dict(reason=_reason(len(chats), said), proposer=Proposer.agent_named(AGENT),
                  evidence=_sources(ids, by_id), now=naive_utc(run.now), known=allowed)
    return said, dict(title=title, text=text, number=number, common=common, now=run.now, seen=run.seen)


def _fix_at_once(run: _Filing, item: dict[str, Any], said: Said, card: dict[str, Any]) -> tuple[Said, _Plan]:
    """다른 말 — 서로 다른 손님 둘 이상이 들었으면 그 항목을 바로 고친다. 앞 엇갈림 카드의 손님도 같은 말을 들었으니 근거의
    손님 수에 더해 돌려준다. 바로 고칠 수 없으면 넣는 함수가 없다(부르는 쪽이 놓을 자리 판정으로)."""
    session = run.session
    wanted = item.get("key").strip() if isinstance(item.get("key"), str) else ""
    fixed, merged, customers = _fix_text(session, item, wanted, set(said.chats))
    said = dataclasses.replace(said, heard=customers)
    if _duplicate(card["text"], run.seen) == "rejected_before":  # 관리자가 거절 · 지운 말 — 손님이 둘이어도 다시 안 고친다
        return said, _Plan("rejected_before")
    if fixed is None:
        return said, _Plan(merged=merged)
    if owner_decided(session, wanted):  # 관리자가 ③ 답으로 정한 지식 — 놓을 자리 판정 · 카드 길로(:mod:`.owner`)
        run.stopped.add(card["number"])
        return said, _Plan(merged=merged)
    reason = f"넘긴 상담 배우기 · 지금 지식과 다른 직원 답 · 서로 다른 손님 {customers}곳 — {said.why}"[:500]
    code, make = _filer(session, {**item, "op": UPDATE},
                        **{**card, "text": fixed, "common": {**card["common"], "reason": reason}},
                        approved=run.approved, skip_gates=SKIP)
    return said, _Plan(code, make, merged, "differs_fixed", fix=make is not None)


def _plan(run: _Filing, number: int, item: dict[str, Any]) -> _Plan:
    """안 하나의 관문 → 바로 고침(다른 말) → 놓을 자리 판정."""
    code, title, text, why, ids = _check(item, run.by_id, run.known)
    if code is None and run.counts["filed"] >= MAX_FILED:
        code = "cap"
    if code is not None:
        return _Plan(code)
    said, card = _said_and_card(run, number, title, text, why, ids)
    plan = _Plan()
    if item.get("op") == DIFFERS:
        said, plan = _fix_at_once(run, item, said, card)
    if plan.make is None and plan.code not in ("same", "rejected_before"):  # 놓을 자리 판정(모듈 설명)
        code, make, same, done, waited = _placed(run.session, item, card, said=said, replies=_replies(ids, run.by_id),
                                                 known=run.known, approved=run.approved, cfg=run.cfg, client=run.client)
        plan = _Plan(code, make, sorted({*plan.merged, *same}), done, waited)
    return dataclasses.replace(plan, card=card)


def _store(run: _Filing, item: dict[str, Any], plan: _Plan) -> Optional[str]:
    """안을 넣고(커밋) 바로 반영까지 — 막힌 까닭 코드(넣었으면 ``None``)."""
    session, card = run.session, plan.card
    try:
        change = plan.make()
        session.commit()
        run.remember(card)
        auto, held_back = auto_unless_owner(session, change, run.auto)  # 관리자가 정한 지식을 고치는 안은 승인 대기로
        if held_back:
            run.stopped.add(card["number"])
        extra = after_filed(session, change, waited=plan.waited, merged=plan.merged, auto=auto, now=run.now)
        if extra == "applied":
            run.applied.append(change.item_key)
        if plan.done is not None and (extra == "applied" or plan.done != "differs_fixed"):
            run.count(plan.done)
        session.commit()
        if extra:  # 넣은 수(filed)와 따로 센다 — 바로 반영함 · 반영이 막혀 승인 대기에 남음
            run.count(extra)
    except BrainStoreError as exc:  # 관문 · 글 관문 · 근거 · 거절 · 대상 · 꼴 — 넣지 않고 센다
        session.rollback()
        code = _store_code(exc)
        if plan.fix:  # 바로 고침이 관문에 막혔다 — 카드로
            return _try_card(session, str(item.get("key") or "").strip() or None, card, fallback=code)
        return code
    return plan.code


def file_proposals(session: Any, raw: Sequence[dict[str, Any]], cases: Sequence[dict[str, Any]], *,
                   now: datetime.datetime, known: str, approved: Sequence[str],
                   auto: Optional[AutoLearn] = None, cfg: Any = None, client: Any = None) -> dict[str, int]:
    """관문(우리 쪽) → 놓을 자리 판정 → 되풀이 문턱 → 제안 길. 넣은 수(``filed``) · 바로 반영한 수(``applied``) · 엇갈림 카드 수
    (``conflict_card``) · 바로 고침(``differs_fixed`` — 바로 반영한 것만) · 판정으로 넣은 새 지식(``placed_new``) · 더함
    (``placed_added``) · 기다리는 말로 모음(``held``) · 기다리던 말을 올림(``promoted``)과 막힌 까닭별 수. 넣은 안마다 커밋한다.

    Args:
        cases: 이번에 두뇌에 보낸 사례(차례 id · 상담 id · 가린 직원 답 · 넘긴 까닭).
        known: 숫자 허용 글(회사 지식 반영 · 확정 + 상담 승인 지식).
        approved: 반영된 지식 글(같음 관문).
        auto: 바로 반영(:mod:`handoff_learning.gates` 설명 — 없으면 승인 대기로만).
        cfg · client: 놓을 자리 판정자(학습 돈 줄 · 패널 설정 — 끼운 판정자도 ``cfg`` 도 없으면 ``place_unavailable``).
    """
    by_id = {case["turn_id"]: case for case in cases}
    run = _Filing(session, by_id, now, known, approved, auto, cfg, client, seen=seen_proposals(session))
    held.expire(session, now)
    session.commit()
    for number, item in enumerate(raw[:MAX_FILED * 2], start=1):
        plan = _plan(run, number, item)
        code = plan.code if plan.make is None else _store(run, item, plan)
        if code == "conflict_card":
            run.remember(plan.card)
        run.count(code or "filed")
    if run.stopped:  # 관리자가 정한 지식이라 사람 없는 길을 멈춘 안 수(:data:`handoff_learning.owner.OWNER_REDO`)
        run.counts[OWNER_REDO] = len(run.stopped)
    _embed_applied(session, run.applied, now)
    return run.counts
