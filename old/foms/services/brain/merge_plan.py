"""회사 지식 합치기 카드 — 막기 · 연결 가름 · 다른 이름 · 숫자 · 카드 만들기(설계 글 ``docs/specs/2026-11-29-brain-merge-card_SPEC.md``).

합치기 카드 = 남길 지식에 대한 **고침 제안 줄 하나**(``op = update`` · 액션 이름 :data:`.constants.MERGE_ACTION` — 마이그레이션
없음, 1절). 은퇴할 지식은 근거 줄 ``merge:<키>@<판>`` 으로만 싣고(``@`` 는 키 꼴에 없어 가르기가 안전하다), **옮겨 갈 연결 목록은
저장하지 않는다** — 카드를 그릴 때(:mod:`.merge_view`)와 승인할 때(:mod:`.merge_apply`) 같은 함수 :func:`plan_moves` 로 지금
연결에서 다시 센다.

- :func:`merge_problems` — 막기(4절): 유형 · 브랜드(라홈끼리 · 공통끼리만 — 하우드 · 라홈 + 공통 섞임은 막음) · 층 · 보기 범위 ·
  상태 · 은퇴 수(1 ~ 5) · 남길 지식이 은퇴 목록에 있음. 까닭 코드만 돌려준다.
- :func:`plan_moves` — 연결 가름(2절 5): 옮김 · 뺌(남길 지식에 이미 있음 · 자기 자신으로 감) · 그대로(허용 짝 · 좁힘 · 개수 상한 ·
  근거 종류 끝 · 맞서는 짝 · 고리 · 바깥 자리). **반영과 같은 차례로 흉내 낸다** — 뺌을 먼저, 그다음 연결마다 빼기 → 더하기, 개수
  상한 · 맞서는 짝 · 고리는 이 합치기에서 이미 뺀 · 옮긴 연결까지 얹어 센다. ``supersedes`` 는 옮기지 않는다(옮기면 남길 지식의
  유효 끝이 찍힌다 — :func:`.apply._end_superseded`).
- :func:`merged_aliases` — 다른 이름 옮기기(2절 7): 은퇴할 지식의 대표 이름 · 이름(문서 id 인 옮긴 이름은 뺀다) · 다른 이름 ·
  숨은 이름. 남길 지식 이름 · 대표 이름 · 이미 있는 다른 이름과 같은 말(:func:`.labels.norm`)은 뺀다. 칸 상한을 넘은 수를 센다.
- :func:`propose_merge` — 카드 하나 만들기(관리자 스크립트 · 나중의 화면이 같이 쓴다). 사장님이 승인해야 반영된다. 에이전트 관문
  셋(돈 드는 판정)은 돌리지 않고, 숫자는 합치는 지식들의 지금 글에 있던 것만 받는다(4절 6).
커밋은 호출자 몫이다(``flush`` 만).
"""

from __future__ import annotations

import datetime
from dataclasses import dataclass, field
from typing import Any, Optional, Sequence

from sqlalchemy import and_, or_, select

from foms.persistence.brain.models import BrainChange, BrainLink
from foms.services.brain.constants import (
    ACYCLIC_KINDS, BRAND_COMMON, CHANGE_OPEN, GRADE_B, LINK_OPS, MAX_REASON, MAX_TEXT, MERGE_ACTION, OBJECT_OPS,
    OP_UPDATE, OPPOSED_KINDS, STATUS_ACTIVE, cardinality, link_allowed,
)
from foms.services.brain.errors import BrainGateError, BrainMergeBlockedError, BrainOpenProposalError, BrainShapeError
from foms.services.brain.external import missing_refs
from foms.services.brain.gates import FAIL, merge_gates, numbers_known, object_problems, payload_gates, text_gates
from foms.services.brain.labels import labels_of, norm
from foms.services.brain.link_rules import MAX_WALK, end_problem, opposed_exists
from foms.services.brain.proposals import _insert, link_target_type
from foms.services.brain.quality import out_degree
from foms.services.brain.schemas import prop_of
from foms.services.brain.store import current_link, current_object, in_force, is_current, kst_day, values_of
from foms.services.datetime_kst import now_utc_naive

#: 합칠 수 있는 유형(4절 1 — 공통 층 · 다른 이름 칸 있음). 옵션 · 제품 라인 · 기준 답 · 사장님 결정 · 관찰 · 에이전트 일은 안 된다.
MERGE_TYPES: frozenset[str] = frozenset({"fact", "price_rule", "policy", "spec", "term"})
#: 합칠 수 있는 브랜드(사장님 11-29 "라홈만" — 라홈끼리 또는 공통끼리, 섞임 막음).
MERGE_BRANDS: frozenset[str] = frozenset({"LAHOM", BRAND_COMMON})
MAX_RETIRE = 5
MERGE_REF, MERGE_OF = "merge:", "merge_of:"
PROPOSER = "agent:brain_merge"
MOVE, DROP, STAY = "move", "drop", "stay"
#: 옮기지 않는 연결 종류(모듈 설명 — 은퇴한 지식에 그대로 둔다).
NEVER_MOVED: frozenset[str] = frozenset({"supersedes"})
_NOT_RUN = {"conflict": "not_run", "evidence": "not_run", "eval": "unavailable"}


def merge_ref(key: str, version: int) -> str:
    """은퇴할 지식 근거 줄 하나."""
    return f"{MERGE_REF}{key}@{int(version)}"


def retire_refs(evidence: Any) -> list[tuple[str, int]]:
    """근거 줄 → (은퇴할 키, 판) 목록(꼴이 틀린 줄은 뺀다)."""
    out = []
    for line in evidence or []:
        if isinstance(line, str) and line.startswith(MERGE_REF):
            key, _at, version = line[len(MERGE_REF):].rpartition("@")
            if key and version.isdigit():
                out.append((key, int(version)))
    return out


def merge_problems(keep: Any, retired: Sequence[Any]) -> list[str]:
    """막는 까닭 코드(빈 목록이면 합칠 수 있다) — 만들 때 · 승인할 때 같이 본다(4절 1 ~ 4)."""
    codes = set() if 1 <= len(retired) <= MAX_RETIRE else {"count"}
    rows = [keep, *retired]
    if any(row is None for row in rows):
        return sorted(codes | {"missing"})
    keys = [row.item_key for row in retired]
    if keep.item_key in keys:
        codes.add("keep_listed")
    if len(set(keys)) != len(keys):
        codes.add("twice")
    if any(row.item_type not in MERGE_TYPES for row in rows):
        codes.add("type")
    brands = {row.brand for row in rows}
    if not brands <= MERGE_BRANDS:
        codes.add("brand")
    elif len(brands) > 1:
        codes.add("mixed_brand")
    if len({row.layer for row in rows}) > 1:
        codes.add("layer")
    if len({row.visibility for row in rows}) > 1:
        codes.add("visibility")
    if any(row.status != STATUS_ACTIVE for row in rows):
        codes.add("status")
    return sorted(codes)


def numbers_ok(text: Optional[str], rows: Sequence[Any]) -> bool:
    """남길 글의 숫자가 모두 합치는 지식들의 지금 글에 있던 숫자인가(4절 6 — 회사 전체 확정 글보다 좁다)."""
    return numbers_known(text or "", "\n".join(row.text or "" for row in rows))


def merged_aliases(keep: Any, retired: Sequence[Any]) -> tuple[list[str], int]:
    """남길 지식의 새 다른 이름 목록 · 칸 상한(개수 · 글자 수)을 넘어 넣지 못한 수(모듈 설명)."""
    prop = prop_of(keep.item_type, "payload.aliases")
    most, longest = (prop.max_items or 20, prop.max_len or 60) if prop is not None else (20, 60)
    own = labels_of(keep.name, keep.payload)
    out = list(own["alt"])
    taken = {norm(keep.name), norm(own["pref"]), *(norm(word) for word in out)}
    extra = 0
    for row in retired:
        labels = labels_of(row.name, row.payload)
        doc_id = (row.payload or {}).get("doc_id") if isinstance(row.payload, dict) else None
        for word in [labels["pref"], *([row.name] if row.name != doc_id else []), *labels["alt"], *labels["hidden"]]:
            if not norm(word) or norm(word) in taken:
                continue
            taken.add(norm(word))
            if len(out) < most and len(word.strip()) <= longest:
                out.append(word.strip())
            else:
                extra += 1
    return out, extra


@dataclass(frozen=True)
class Move:
    """연결 하나의 가름 — ``link`` 는 지금 연결 줄, ``new`` 는 옮긴 뒤 (종류, 시작, 끝)(뺌 · 그대로는 ``None``)."""

    verdict: str
    link: Any
    new: Optional[tuple[str, str, str]] = None


@dataclass
class _Sim:
    """반영 차례 흉내 — 이 합치기가 뺀 · 더한 연결(유효 기간 안 것)을 DB 위에 얹어 센다."""

    session: Any
    today: datetime.date
    added: set = field(default_factory=set)
    live_added: set = field(default_factory=set)
    live_removed: set = field(default_factory=set)

    def live(self, link: Any) -> bool:
        return link.valid_to is None or link.valid_to >= self.today

    def remove(self, link: Any) -> None:
        if self.live(link):
            self.live_removed.add((link.kind, link.from_key, link.to_key))

    def restore(self, link: Any) -> None:
        self.live_removed.discard((link.kind, link.from_key, link.to_key))

    def add(self, new: tuple[str, str, str], live: bool) -> None:
        self.added.add(new)
        if live:
            self.live_added.add(new)

    def degree(self, start: str, kind: str) -> int:
        """시작 항목에서 나가는 그 종류 연결 수(반영 때 :func:`.quality.check_link_limit` 가 세는 수)."""
        moved = sum(1 for k, f, _t in self.live_added if (k, f) == (kind, start))
        gone = sum(1 for k, f, _t in self.live_removed if (k, f) == (kind, start))
        return out_degree(self.session, start, kind, self.today) + moved - gone

    def opposed(self, kind: str, a: str, b: str) -> bool:
        other = OPPOSED_KINDS.get(kind)
        if other is None:
            return False
        return bool({(other, a, b), (other, b, a)} & self.live_added) or opposed_exists(self.session, kind, a, b,
                                                                                      self.today)

    def reaches(self, kind: str, start: str, goal: str) -> bool:
        """:func:`.link_rules.reaches` 와 같은 걸음 — 이 합치기가 뺀 연결은 빼고 더한 연결은 넣는다."""
        seen, frontier = {start}, [start]
        while frontier:
            rows = self.session.execute(select(BrainLink.from_key, BrainLink.to_key).where(
                BrainLink.kind == kind, BrainLink.from_key.in_(frontier), is_current(BrainLink),
                in_force(BrainLink, self.today))).all()
            edges = [t for f, t in rows if (kind, f, t) not in self.live_removed]
            edges += [t for k, f, t in self.live_added if k == kind and f in frontier]
            frontier = []
            for key in edges:
                if key == goal:
                    return True
                if key not in seen:
                    seen.add(key)
                    frontier.append(key)
            if len(seen) > MAX_WALK:
                return True
        return False


def _movable(session: Any, keep: Any, new: tuple[str, str, str], sim: _Sim) -> bool:
    """옮긴 연결이 반영 동작의 링크 더하기 검사(허용 짝 · 좁힘 · 개수 상한 · 링크 제약 · 바깥 자리)를 지나나."""
    kind, start, end = new
    if kind in NEVER_MOVED:
        return False
    source = keep if start == keep.item_key else current_object(session, start)
    to_type = keep.item_type if end == keep.item_key else link_target_type(session, end)
    if source is None or to_type is None or not link_allowed(source.item_type, kind, to_type):
        return False
    high = cardinality(source.item_type, kind, source.payload)[1]
    if high is not None and sim.degree(start, kind) >= high:
        return False
    if end_problem(source.item_type, source.payload, kind, to_type) or sim.opposed(kind, start, end):
        return False
    if kind in ACYCLIC_KINDS and sim.reaches(kind, end, start):
        return False
    return not missing_refs(session, [end])[0]


def plan_moves(session: Any, keep: Any, retired: Sequence[Any], today: datetime.date) -> list[Move]:
    """은퇴할 지식에 닿은 지금 연결(나가는 것 · 들어오는 것)을 반영 차례로 가른다(모듈 설명)."""
    gone = {row.item_key for row in retired}
    links = session.execute(select(BrainLink).where(
        is_current(BrainLink), or_(BrainLink.from_key.in_(sorted(gone)), BrainLink.to_key.in_(sorted(gone))))
        .order_by(BrainLink.kind, BrainLink.from_key, BrainLink.to_key)).scalars().all()
    sim = _Sim(session, today)
    out, rest = [], []
    for link in links:
        new = (link.kind, *(keep.item_key if key in gone else key for key in (link.from_key, link.to_key)))
        if new[1] == new[2] or current_link(session, *new) is not None:  # 자기 자신 · 남길 지식에 이미 있음
            out.append(Move(DROP, link))
            sim.remove(link)
        else:
            rest.append((link, new))
    for link, new in rest:
        sim.remove(link)  # 그 연결의 빼기를 먼저(개수 상한 자리를 먼저 비운다)
        if new in sim.added:
            out.append(Move(DROP, link))
        elif _movable(session, keep, new, sim):
            sim.add(new, sim.live(link))
            out.append(Move(MOVE, link, new))
        else:
            sim.restore(link)
            out.append(Move(STAY, link))
    return out


def _no_open(session: Any, keys: Sequence[str]) -> None:
    """닿는 지식(항목 · 그 항목의 링크 · 다른 열린 합치기 카드가 은퇴시킬 지식)에 열린 제안이 있으면 만들지 않는다(4절 5)."""
    hit = session.execute(select(BrainChange.id).where(BrainChange.status == CHANGE_OPEN, or_(
        and_(BrainChange.op.in_(OBJECT_OPS), BrainChange.item_key.in_(keys)),
        and_(BrainChange.op.in_(LINK_OPS), or_(BrainChange.link_from.in_(keys), BrainChange.link_to.in_(keys)))))
        .limit(1)).first()
    cards = session.execute(select(BrainChange.evidence).where(BrainChange.status == CHANGE_OPEN,
                                                               BrainChange.action == MERGE_ACTION)).scalars()
    if hit is not None or any(key in keys for evidence in cards for key, _v in retire_refs(evidence)):
        raise BrainOpenProposalError("닿는 지식에 승인을 기다리는 제안이 있다")


def propose_merge(session: Any, *, keep: str, retire: Sequence[str], reason: str, text: Optional[str] = None,
                  now: Optional[datetime.datetime] = None) -> BrainChange:
    """합치기 카드 하나(남길 지식 고침 제안 — 1절 표). ``text`` 가 없으면 남길 지식의 지금 글.

    Raises:
        BrainShapeError · BrainMergeBlockedError(까닭 코드) · BrainOpenProposalError · BrainGateError · BrainRejectedError.
    """
    now = now or now_utc_naive()
    keys = list(retire) if isinstance(retire, (list, tuple)) else []
    if not isinstance(keep, str) or not keys or not all(isinstance(k, str) for k in keys):
        raise BrainShapeError(["keep · retire: 남길 키 하나와 은퇴할 키 목록이어야 한다"])
    if not isinstance(reason, str) or not reason.strip() or len(reason) > MAX_REASON:
        raise BrainShapeError([f"reason: 1 ~ {MAX_REASON}자 글이어야 한다"])
    row = current_object(session, keep)
    rows = [current_object(session, key) for key in keys]
    codes = merge_problems(row, rows)
    if codes:
        raise BrainMergeBlockedError(codes)
    _no_open(session, sorted({keep, *keys}))
    survivor = text if text is not None else row.text
    if not isinstance(survivor, str) or not survivor.strip() or len(survivor) > MAX_TEXT:
        raise BrainShapeError([f"text: 남길 글이 {MAX_TEXT}자 안이어야 한다"])
    before = values_of(row)
    aliases, _extra = merged_aliases(row, rows)
    payload = {**(before["payload"] or {}), "aliases": aliases} if aliases else before["payload"]
    after = {**before, "text": survivor, "payload": payload, "checked_at": kst_day(now).isoformat()}
    problems = object_problems(after, brand=row.brand, layer=row.layer, item_type=row.item_type)
    if problems:
        raise BrainShapeError(problems)
    gates = merge_gates(text_gates([survivor], "\n".join(r.text or "" for r in [row, *rows])),
                        payload_gates(payload, before["payload"]))
    failed = [name for name, value in gates.items() if value == FAIL]
    if failed:
        raise BrainGateError(failed)
    # 글 칸은 늘 싣는다(안 고쳐도 전 = 후) — 등급 B 확인 칸이 남길 글이 되게(3절 끝)
    names = ["text", "checked_at", *(["payload"] if payload != before["payload"] else [])]
    return _insert(session, now=now, op=OP_UPDATE, item_key=keep, brand=row.brand, layer=row.layer,
                   item_type=row.item_type, base_version=row.version,
                   fields={n: {"before": before[n], "after": after[n]} for n in names}, reason=reason.strip(),
                   evidence=[merge_ref(r.item_key, r.version) for r in rows], gates={"form": "pass", **gates, **_NOT_RUN},
                   grade=GRADE_B, proposed_by=PROPOSER, action=MERGE_ACTION)
