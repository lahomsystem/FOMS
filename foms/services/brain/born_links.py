"""딸린 연결 — 만들기 제안이 제 연결을 근거 줄에 싣는 꼴 · 거르기 · 찾기(설계서 ``docs/specs/2026-12-11-born-links_SPEC.md`` 5절 1단계).

새 항목 만들기 제안은 자기에게 닿는 연결을 근거 줄로 함께 싣는다. 반영 때 같은 저장점에서 연결도 들어간다(:mod:`.born_apply`).

- 들어오는 연결 ``link:<종류>:<시작 키>`` — 묶음 카드가 쓰는 꼴 그대로(:func:`.bundle_plan.link_refs`). 시작 키 → 이 항목.
- 나가는 연결 ``link_to:<종류>:<끝 키>`` — 이 항목 → 끝 키(바깥 정본 자리 ``calc:`` · ``setting:`` 도 끝이 될 수 있다).
- 이 줄들은 근거 '자리'가 아니다(:func:`.ai_gates.sources` 가 뺀다) — 근거 관문 셈이 바뀌지 않는다.
- 제안을 낼 때 걸러 낸다(:func:`vet_links`) — 허용 짝 밖 · 꼴 틀림 · 자기 자신 · 끝이 지금도 없고 열린 만들기 제안도 없는 줄은 버린다.
- 꼭 있어야 하는 연결(:data:`MANDATORY` — 만드는 규칙의 ``applies_to``, 값 규칙의 ``value_from``)은 반영 때 못 넣으면 만들기도 되돌린다.
- 사람 없이 반영하는 길에서 ``option/<분류>-<옵션>`` → ``option/group-<분류>`` ``broader`` 한 가지만 직접 넣는다
  (:func:`group_broader` — 사장님 2026-12-11. :data:`.constants.AUTO_LINK_KINDS` 에는 ``broader`` 를 더하지 않는다).
- **숨은 딸린 줄은 사람 없이 넣어도 되는 종류만 싣는다**(설계서 8절 3 — 사장님이 카드에서 못 보는 줄이다): 정한 종류
  (:data:`.constants.AUTO_LINK_KINDS`, 끝이 :data:`.constants.AUTO_LINK_HELD_ENDS` 유형이 아닌 것) · 옵션 → 묶음 ``broader`` · 꼭 있어야 하는
  연결뿐. 그 밖은 싣지 않고 부르는 쪽에 돌려줘(:func:`vet_split`) 예전 길(따로 연결 카드 · 미룸)로 내게 한다.
- AI 가 붙인 줄은 줄 끝에 ``@ai`` 가 붙는다(:func:`ai_line`) — 사람이 만들기를 승인해도 사람 없는 길(배운 것 바로 반영)로 넣어
  'AI 가 배운 것'에서 되돌릴 수 있다.
- 되살리지 않는다(:func:`revived`) — 같은 연결이 한 번이라도 있었거나(닫힌 것 포함) 거절 · 되돌린 이력이 있으면 쓸기 · 기다리던 줄은
  다시 넣지 않고, 열린 같은 제안이 있으면 카드를 또 만들지 않는다.

이 모듈은 제안 · 반영 모듈을 가져오지 않는다(``proposals`` 가 이 모듈을 부른다 — 고리 끊기).
"""

from __future__ import annotations

import datetime
from dataclasses import dataclass
from typing import Any, Iterable, Optional

from sqlalchemy import Text, cast, or_, select

from foms.persistence.brain.models import BrainChange, BrainLink
from foms.services.brain.constants import (
    AGENT_WORK_TYPES, ALLOWED_LINKS, AUTO_LINK_HELD_ENDS, AUTO_LINK_KINDS, BORN_IN_REF, BORN_OUT_REF, BUNDLE_ACTIONS, CHANGE_APPLIED,
    CHANGE_OPEN, CHANGE_REJECTED, GROUP_KEY_HEAD, LINK_CLOSE_ACTION, MAX_EVIDENCE, OP_CREATE, OP_LINK_ADD,
    OP_LINK_REMOVE, RECHECK_ACTION, external_type, link_allowed,
)
from foms.services.brain.gates import end_key_problems, key_problems
from foms.services.brain.store import current_object

__all__ = ["AI_MARK", "AI_PROPOSER", "BORN_ACTION", "BORN_CHILD", "BORN_OF", "BornLine", "IN", "MANDATORY", "OUT", "WAIT_DAYS",
           "ai_line", "auto_born_ok", "carriable", "group_broader", "has_open_create", "mandatory", "parse", "revived",
           "vet_links", "vet_split", "waiting"]

IN, OUT = "in", "out"
#: 딸린 연결 제안을 만든 · 닫은 액션 이름(:mod:`.actions`) · 그 제안의 근거 줄 머리(``born_of:<만들기 제안 번호>``).
BORN_ACTION, BORN_CHILD, BORN_OF = "born_link", "born", "born_of:"
#: 꼭 있어야 하는 연결(항목 유형, 종류) — 나가는 줄만. 못 넣으면 그 만들기도 되돌린다.
MANDATORY: frozenset[tuple[str, str]] = frozenset({("build_rule", "applies_to"), ("bom_rule", "value_from")})
#: 기다리는 연결을 찾는 기간(일) · 한 번에 훑는 만들기 제안 수 상한.
WAIT_DAYS, SCAN_LIMIT = 90, 500
_HEADS = {BORN_IN_REF: IN, BORN_OUT_REF: OUT}
#: AI 가 붙인 줄의 끝 표시 · 그 줄을 사람 없는 길로 넣을 때의 제안한 이(:data:`.apply.AUTO_PROPOSERS` 와 같다 — 시험이 맞춘다).
AI_MARK, AI_PROPOSER = "@ai", "agent:cs_handoff_learning"
#: 'AI 가 배운 것'에서 지운 제안의 닫은 액션 이름(:data:`.learned.UNDONE` — 그 모듈은 반영 모듈을 가져와 여기서 못 부른다, 시험이 맞춘다).
UNDONE_ACTION = "auto_learn_undone"


@dataclass(frozen=True)
class BornLine:
    """딸린 연결 한 줄 — 방향(``in`` · ``out``) · 종류 · 다른 쪽 키 · AI 가 붙였는지(``ai`` — 줄 끝 :data:`AI_MARK`)."""

    direction: str
    kind: str
    other: str
    ai: bool = False

    def ref(self) -> str:
        """근거 줄 글."""
        return f"{BORN_IN_REF if self.direction == IN else BORN_OUT_REF}{self.kind}:{self.other}{AI_MARK if self.ai else ''}"

    def ends(self, key: str) -> tuple[str, str]:
        """``key`` 항목 기준 (시작 키, 끝 키)."""
        return (self.other, key) if self.direction == IN else (key, self.other)


def ai_line(direction: str, kind: str, key: str) -> str:
    """AI 가 붙이는 딸린 줄 하나 — 보통 줄 뒤에 :data:`AI_MARK` 를 붙인 글(예 ``link_to:applies_to:product/x@ai``).
    :func:`parse` 가 읽고, 반영(:mod:`.born_apply`)은 이 줄을 사람이 만들기를 승인해도 사람 없는 길로 넣는다."""
    return BornLine(direction, kind, key, True).ref()


def parse(evidence: Any) -> list[BornLine]:
    """근거 줄 → 딸린 연결 줄 목록(꼴이 틀린 줄은 뺀다 · 같은 (방향, 종류, 다른 쪽)은 먼저 나온 한 줄만)."""
    out: list[BornLine] = []
    for line in evidence or []:
        if not isinstance(line, str):
            continue
        for head, direction in _HEADS.items():
            if line.startswith(head):
                rest = line[len(head):]
                ai = rest.endswith(AI_MARK)
                kind, _sep, other = (rest[:-len(AI_MARK)] if ai else rest).partition(":")
                if kind and other and not any((o.direction, o.kind, o.other) == (direction, kind, other) for o in out):
                    out.append(BornLine(direction, kind, other, ai))
                break
    return out


def mandatory(item_type: Optional[str], kind: str, direction: str) -> bool:
    """꼭 있어야 하는 연결인가(:data:`MANDATORY` — 나가는 줄만)."""
    return direction == OUT and (item_type, kind) in MANDATORY


def group_broader(kind: str, from_key: str, to_key: str) -> bool:
    """``option/<분류>-<옵션>`` → ``option/group-<분류>`` 의 ``broader`` 꼴인가(키 꼴만 본다 — 유형은 반영이 따로 본다)."""
    if kind != "broader" or not to_key.startswith(GROUP_KEY_HEAD) or from_key.startswith(GROUP_KEY_HEAD):
        return False
    head = f"option/{to_key[len(GROUP_KEY_HEAD):]}-"
    return len(head) > len("option/-") and from_key.startswith(head) and len(from_key) > len(head)


def auto_born_ok(change: Any) -> bool:
    """사람 없이 반영하는 길이 받는 딸린 연결인가 — 딸린 연결 제안 + 옵션 → 묶음 ``broader`` 꼴."""
    return change.action == BORN_ACTION and group_broader(change.link_kind, change.link_from, change.link_to)


def _open_create_type(session: Any, key: str) -> Optional[str]:
    """그 키로 열린 만들기 제안이 있으면 그 유형."""
    return session.execute(select(BrainChange.item_type).where(
        BrainChange.op == OP_CREATE, BrainChange.status == CHANGE_OPEN, BrainChange.item_key == key,
    ).order_by(BrainChange.id.desc()).limit(1)).scalar_one_or_none()


def has_open_create(session: Any, key: str) -> bool:
    """그 키로 열린 만들기 제안이 있나(아직 승인 안 된 이어질 대상)."""
    return _open_create_type(session, key) is not None


def _other_type(session: Any, direction: str, other: str) -> Optional[str]:
    """다른 쪽의 유형 — 바깥 자리(나가는 줄만) · 지금 항목 · 열린 만들기 제안. 어디에도 없으면 ``None``."""
    ext = external_type(other)
    if ext is not None:
        return ext if direction == OUT else None
    current = current_object(session, other)
    return current.item_type if current is not None else _open_create_type(session, other)


def carriable(line: BornLine, key: str, item_type: str, other_type: str) -> bool:
    """이 줄을 만들기 제안에 숨은 딸린 줄로 실어도 되나 — 사람 없이 넣어도 되는 것만(모듈 설명).

    꼭 있어야 하는 연결 · 옵션 → 묶음 ``broader`` · 정한 종류(:data:`.constants.AUTO_LINK_KINDS`)이면서 어느 쪽 끝도
    :data:`.constants.AUTO_LINK_HELD_ENDS` 유형이 아닌 것."""
    start, end = line.ends(key)
    start_type, end_type = (other_type, item_type) if line.direction == IN else (item_type, other_type)
    if mandatory(item_type, line.kind, line.direction):
        return True
    if line.kind == "about" and item_type in AGENT_WORK_TYPES:
        return True  # 엇갈림 · 물음 카드가 다루는 대상 그 자체 — 카드에 보이므로 숨은 줄이 아니다
    if group_broader(line.kind, start, end):
        return (start_type, end_type) == ("option", "option")
    return line.kind in AUTO_LINK_KINDS and not ({start_type, end_type} & AUTO_LINK_HELD_ENDS)


def vet_split(session: Any, key: str, item_type: str, links: Iterable[tuple[str, str, str]],
              taken: int = 0) -> tuple[list[BornLine], list[BornLine], int]:
    """만들기 제안의 ``links`` (방향, 종류, 다른 쪽 키) → (실을 줄, 싣지 않고 돌려줄 줄, 버린 줄 수).

    버리는 줄: 방향 · 종류 · 키 꼴이 틀림, 자기 자신, 허용 짝 밖, 다른 쪽이 지금도 없고 열린 만들기 제안도 없음,
    근거 칸 상한(:data:`.constants.MAX_EVIDENCE` — ``taken`` 은 이미 찬 칸) 밖. 같은 줄은 한 번만 센다.
    **돌려줄 줄**은 짝은 맞지만 사람 없이 넣어도 되는 종류가 아닌 줄(:func:`carriable`) — 숨겨 싣지 않고 부르는 쪽이 예전 길로 낸다."""
    lines: list[BornLine] = []
    held: list[BornLine] = []
    dropped = 0
    for direction, kind, other in links:
        line = BornLine(str(direction), str(kind), str(other))
        if line in lines or line in held:
            continue
        bad = line.direction not in (IN, OUT) or line.kind not in ALLOWED_LINKS or line.other == key
        if not bad:
            problems = end_key_problems(other) if line.direction == OUT else key_problems(other)
            bad = bool(problems) or (line.direction == IN and external_type(other) is not None)
        other_type = None if bad else _other_type(session, line.direction, other)
        if other_type is None:
            dropped += 1
            continue
        start_type, end_type = (other_type, item_type) if line.direction == IN else (item_type, other_type)
        if not link_allowed(start_type, line.kind, end_type) or taken + len(lines) >= MAX_EVIDENCE:
            dropped += 1
            continue
        if carriable(line, key, item_type, other_type):
            lines.append(line)
        else:
            held.append(line)
    return lines, held, dropped


def vet_links(session: Any, key: str, item_type: str, links: Iterable[tuple[str, str, str]],
              taken: int = 0) -> tuple[list[str], int]:
    """:func:`vet_split` 의 옛 꼴 — (근거 줄 목록, 못 싣는 줄 수 = 버린 줄 + 돌려줄 줄)."""
    lines, held, dropped = vet_split(session, key, item_type, links, taken)
    return [line.ref() for line in lines], dropped + len(held)


def revived(session: Any, kind: str, start: str, end: str) -> Optional[str]:
    """같은 연결(종류, 시작, 끝)이 앞서 있었거나 물은 적이 있으면 그 까닭 — 쓸기 · 기다리던 줄이 되살리지 않게(모듈 설명).

    ``"open"`` 같은 열린 연결 더하기 제안이 있음 · ``"rejected"`` 거절된 적 있음 · ``"undone"`` 'AI 가 배운 것'에서 지움 ·
    ``"rechecked"`` 연결 다시 보기에서 이미 정함 · ``"removed"`` 연결 빼기를 반영함 · ``"closed"`` 닫힌 연결 줄이 있음. 없으면 ``None``.
    지금 연결이 있는지는 보지 않는다(부르는 쪽이 먼저 본다)."""
    rows = session.execute(select(BrainChange.op, BrainChange.status, BrainChange.action, BrainChange.decided_action).where(
        BrainChange.link_kind == kind, BrainChange.link_from == start, BrainChange.link_to == end,
        BrainChange.op.in_((OP_LINK_ADD, OP_LINK_REMOVE)),
    )).all()
    reasons = set()
    for op, status, action, decided in rows:
        if op == OP_LINK_ADD and status == CHANGE_OPEN:
            reasons.add("open")
        elif op == OP_LINK_ADD and status == CHANGE_REJECTED:
            reasons.add("rejected")
        elif status == CHANGE_APPLIED and decided == UNDONE_ACTION:
            reasons.add("undone")
        elif status == CHANGE_APPLIED and (action == RECHECK_ACTION or decided == LINK_CLOSE_ACTION):
            reasons.add("rechecked")
        elif op == OP_LINK_REMOVE and status == CHANGE_APPLIED:
            reasons.add("removed")
    if not reasons and session.execute(select(BrainLink.id).where(
            BrainLink.kind == kind, BrainLink.from_key == start, BrainLink.to_key == end,
            BrainLink.superseded_at.is_not(None)).limit(1)).first() is not None:
        reasons.add("closed")
    for name in ("open", "rejected", "undone", "rechecked", "removed", "closed"):
        if name in reasons:
            return name
    return None


def waiting(session: Any, key: str, now: datetime.datetime) -> list[tuple[BrainChange, BornLine]]:
    """``key`` 항목을 다른 쪽으로 가리키는 딸린 연결 줄이 있는, 최근 반영된 만들기 제안(묶음 카드 빼고) — (제안, 줄) 목록.

    그 항목이 늦게 생겨 아직 못 넣은 연결을 찾는 길이다. 이미 들어간 연결을 거르는 일은 부르는 쪽 몫(없을 때만 넣는다)."""
    since = now - datetime.timedelta(days=WAIT_DAYS)
    rows = session.execute(select(BrainChange).where(
        BrainChange.op == OP_CREATE, BrainChange.status == CHANGE_APPLIED, BrainChange.created_at >= since,
        BrainChange.item_key != key, or_(BrainChange.action.is_(None), BrainChange.action.notin_(BUNDLE_ACTIONS)),
        or_(cast(BrainChange.evidence, Text).contains(f':{key}"', autoescape=True),
            cast(BrainChange.evidence, Text).contains(f':{key}{AI_MARK}"', autoescape=True)),
    ).order_by(BrainChange.id.desc()).limit(SCAN_LIMIT)).scalars().all()  # 넘치면 새 것이 남게 — 넣는 차례는 옛 것부터
    return [(row, line) for row in reversed(rows) for line in parse(row.evidence) if line.other == key]
