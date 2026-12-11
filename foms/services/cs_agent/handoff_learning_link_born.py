"""밤 배우기 끝 이어 붙이기의 '시작을 넓힌 것'(설계 글 ``docs/specs/2026-12-11-born-links_SPEC.md`` 3절 · 5절 4단계).

:mod:`.handoff_learning_link` 의 모듈 설명 6 을 옮겨 온 곳이다(그 모듈이 500줄 래칫을 넘어 나눔 — 동작은 그대로).

(가) 학습 에이전트가 아닌 에이전트 · 자료 들이기가 그 밤 만든 지식(:data:`WIDE_TYPES` — :func:`wide_sources`)도 같은 길로 잇는다. 그 잇기
제안도 근거 관문(서로 다른 사람 둘)을 지나야 하니 근거가 모자란 것은 보내지 않고 수만 센다(``wide_held``). (나) **승인을 기다리는
만들기 카드**(:func:`open_sources` — 아직 지금 판이 없다)도 시작으로 받는다. 지금 판이 없어 잇기 제안을 못 만드니, 7.2 조건이 다 맞아
바로 넣을 수 있던 잇기만 그 카드의 딸린 줄(``link_to:``)로 붙여(:func:`file_born`) 카드를 승인할 때 같이 들어가게 한다. 카드가 그
사이 바뀌었거나(근거 · 값 · 상태) 닫혔으면 붙이지 않는다.

이 모듈은 :mod:`.handoff_learning_link` 를 불러오지 않는다(그쪽이 이쪽을 부르고, 옮긴 이름을 다시 내보낸다).
"""

from __future__ import annotations

import copy
import datetime
from typing import Any, Sequence

from sqlalchemy import or_, select
from sqlalchemy.orm.attributes import flag_modified

from foms.persistence.brain.models import BrainChange, BrainLink, BrainObject
from foms.services.brain import born_links
from foms.services.brain.ai_gates import PASS, evidence_gate
from foms.services.brain.born_links import OUT, parse as parse_born, vet_links
from foms.services.brain.constants import (
    BORN_REF_HEADS, BRAND_COMMON, BUNDLE_ACTIONS, CHANGE_OPEN, MAX_EVIDENCE, MERGE_ACTION, OP_CREATE, SCOPE_ALL, STATUS_ACTIVE,
)
from foms.services.brain.proposals import IMPORT_PROPOSER, Proposer
from foms.services.brain.store import current_object, is_current
from foms.services.cs_agent import handoff_learning_orphans as orphans
from foms.services.cs_agent import photo_learning
from foms.services.cs_agent.handoff_learning_gates import AGENT
from foms.services.cs_agent.send import SEND_BRAND

__all__ = [
    "LEARN_AGENTS", "MAX_SCAN", "OPEN_DAYS", "OPEN_ITEMS", "OpenSource", "SOURCE_TYPES", "WIDE_ITEMS", "WIDE_TYPES", "born_line",
    "day_start", "file_born", "has_out", "mark", "open_sources", "source_evidence", "wide_sources",
]

#: 한 번 훑는 후보 수 상한(:mod:`.handoff_learning_link` 의 ``MAX_SCAN`` 과 같은 값 — 그쪽이 여기서 가져간다).
MAX_SCAN = 500
#: 이을 지식의 만든 이 — 넘긴 상담 배우기 · 사진 학습(학습 에이전트가 쓰는 지식 유형만 — 제품 · 옵션의 다른 이름 고침은 빼고).
LEARN_AGENTS: tuple[str, ...] = tuple(Proposer.agent_named(name).name for name in (AGENT, photo_learning.AGENT))
SOURCE_TYPES: tuple[str, ...] = ("fact", "policy", "situation", "build_rule")
#: 시작을 넓힌 길(다른 에이전트 · 자료 들이기가 만든 지식 · 승인 대기 만들기 카드)의 유형 — 위 넷 + 규격 · 그림 쪽 규칙. 가격 규칙 ·
#: 문구 · 사장님 결정 · 말투 · 옵션 · 제품은 뺀다(그쪽 끝은 바로 넣지 않거나 이름 맞춤이 따로 돈다). 외톨이 · 밤 뒷길은 위 넷 그대로.
WIDE_TYPES: tuple[str, ...] = (*SOURCE_TYPES, "spec", "bom_rule", "drawing_rule", "image_read_rule", "part_kind")
#: 한 번 부르기에 넓힌 길로 받는 지식 수 · 승인 대기 카드를 받는 기간(일) — 학습 에이전트 몫 · 외톨이 자리를 먼저 지킨다.
WIDE_ITEMS, OPEN_ITEMS, OPEN_DAYS = 10, 10, 14


def mark(row: Any) -> str:
    """그 밤 보낸 판 표지 ``<키>@<판>``."""
    return f"{row.item_key}@{row.version}"


def day_start(day: str) -> datetime.datetime:
    """KST 날 0시(UTC naive — 판 기록 시각과 같은 꼴)."""
    return datetime.datetime.combine(datetime.date.fromisoformat(day), datetime.time()) - datetime.timedelta(hours=9)


def has_out(session: Any, rows: Sequence[Any]) -> set[str]:
    """나가는 잇기가 지금 있는 키."""
    keys = [row.item_key for row in rows]
    return set(session.scalars(select(BrainLink.from_key).where(is_current(BrainLink), BrainLink.from_key.in_(keys))
                               .distinct())) if keys else set()


def source_evidence(session: Any, rows: Sequence[Any]) -> dict[str, list[str]]:
    """이을 지식마다 그 판을 만든 제안의 근거(사례 · 직원) — 잇기 제안의 근거 관문(서로 다른 사람 둘)이 같은 근거로 지난다."""
    ids = sorted({int(row.change_id) for row in rows if row.change_id is not None and not isinstance(row, OpenSource)})
    found = dict(session.execute(select(BrainChange.id, BrainChange.evidence).where(BrainChange.id.in_(ids))).all()) if ids else {}
    return {row.item_key: row.evidence_lines() if isinstance(row, OpenSource)
            else [e for e in (found.get(row.change_id) or []) if isinstance(e, str) and not e.startswith(BORN_REF_HEADS)][:MAX_EVIDENCE]
            for row in rows}


def wide_sources(session: Any, day: str, sent: frozenset[str], *, limit: int) -> tuple[list[Any], int]:
    """시작을 넓힌 것 하나(모듈 설명 가) — 학습 에이전트가 아닌 에이전트 · 자료 들이기가 그 밤 만든 지식(:data:`WIDE_TYPES` · 모두가
    보는 · 라홈 · 공통) 가운데 나가는 잇기가 없는 것, 새 것부터 ``limit`` 개. 잇기 제안이 근거 관문(서로 다른 사람 둘)을 지나야 하니
    근거가 모자란 것은 보내지 않는다. (보낼 것, 근거가 모자라 뺀 수)."""
    if limit <= 0:
        return [], 0
    rows = [row for row in session.scalars(
        select(BrainObject).where(
            is_current(BrainObject), BrainObject.status == STATUS_ACTIVE, BrainObject.item_type.in_(WIDE_TYPES),
            BrainObject.created_by.notin_(LEARN_AGENTS), BrainObject.visibility == SCOPE_ALL,
            or_(BrainObject.created_by.like("agent:%"), BrainObject.created_by == IMPORT_PROPOSER.name),
            BrainObject.brand.in_((SEND_BRAND, BRAND_COMMON)), BrainObject.recorded_at >= day_start(day))
        .order_by(BrainObject.recorded_at.desc(), BrainObject.item_key).limit(MAX_SCAN)) if mark(row) not in sent]
    linked = has_out(session, rows)
    rows = [row for row in rows if row.item_key not in linked]
    evidence = source_evidence(session, rows) if rows else {}
    ready = [row for row in rows if evidence_gate(evidence.get(row.item_key, [])) == PASS]
    return ready[:limit], len(rows) - len(ready)


class OpenSource:
    """승인을 기다리는 만들기 카드(``op`` 만들기 · 열림)를 이을 지식 자리에 세우는 얇은 껍데기(모듈 설명 나).

    고르기 · 거르기가 읽는 칸(키 · 유형 · 이름 · 글 · 값 묶음 · 브랜드 · 보기 범위 · 상태)만 카드의 '넣을 값'에서 옮긴다. 보기 범위가
    카드에 없으면 ``None`` 이라 바로 넣는 길이 막힌다. ``version`` 은 카드 번호(``c<번호>``) — 보낸 판 표지가 지식 판과 섞이지 않게.
    ``evidence`` · ``fields`` · ``base_version`` 은 읽은 때의 사본이다(:func:`file_born` 이 그 사이 바뀌었는지 본다)."""

    def __init__(self, change: Any) -> None:
        fields = copy.deepcopy(change.fields) if isinstance(change.fields, dict) else {}
        after = {name: (value.get("after") if isinstance(value, dict) else None) for name, value in fields.items()}
        self.change_id = int(change.id)
        self.item_key, self.item_type, self.brand, self.layer = change.item_key, change.item_type, change.brand, change.layer
        self.name, self.text, self.payload = after.get("name"), after.get("text"), after.get("payload")
        self.visibility, self.status, self.valid_to = after.get("visibility"), STATUS_ACTIVE, None
        self.version = f"c{self.change_id}"
        self.created_by = change.proposed_by
        self.fields, self.base_version = fields, change.base_version
        self.evidence = [e for e in (change.evidence or []) if isinstance(e, str)]
        self.link_to = {(line.kind, line.other) for line in parse_born(self.evidence) if line.direction == OUT}

    def evidence_lines(self) -> list[str]:
        """사람 · 사례 근거만(딸린 연결 줄은 뺀다)."""
        return [e for e in self.evidence if not e.startswith(BORN_REF_HEADS)][:MAX_EVIDENCE]


def open_sources(session: Any, day: str, sent: frozenset[str], *, limit: int) -> list[OpenSource]:
    """승인을 기다리는 만들기 카드(모듈 설명 나) — 그 밤부터 거슬러 :data:`OPEN_DAYS` 일 안에 낸 · 아직 열린 · 라홈 · 공통 ·
    :data:`WIDE_TYPES` 카드, 새 것부터 ``limit`` 개. 반영 때 딸린 줄을 넣지 않는 카드(자료 들이기 · 합치기 · 묶음 · 되돌리기)와 이미
    나가는 딸린 줄이 있는 카드 · 14일 안에 물은 키 · 그 키의 지금 판이 이미 있는 카드는 뺀다."""
    if limit <= 0:
        return []
    today = datetime.date.fromisoformat(day)
    rows = session.scalars(select(BrainChange).where(
        BrainChange.op == OP_CREATE, BrainChange.status == CHANGE_OPEN, BrainChange.item_type.in_(WIDE_TYPES),
        BrainChange.brand.in_((SEND_BRAND, BRAND_COMMON)), BrainChange.proposed_by != IMPORT_PROPOSER.name,
        BrainChange.rollback_of_version.is_(None), BrainChange.created_at >= day_start(day) - datetime.timedelta(days=OPEN_DAYS),
        or_(BrainChange.action.is_(None), BrainChange.action.notin_((MERGE_ACTION, *BUNDLE_ACTIONS))))
        .order_by(BrainChange.id.desc()).limit(MAX_SCAN)).all()
    asked, seen, out = orphans.asked_days(session, today), set(), []
    for row in rows:
        if row.item_key in seen or row.item_key in asked:
            continue
        seen.add(row.item_key)
        source = OpenSource(row)
        if not source.link_to and mark(source) not in sent and current_object(session, row.item_key) is None:
            out.append(source)
        if len(out) >= limit:
            break
    return out


def born_line(kind: str, key: str, plain: str) -> str:
    """AI 가 붙이는 딸린 줄 하나 — AI 표시가 붙은 줄(:func:`foms.services.brain.born_links.ai_line`). 그 함수가 아직 없으면 ``plain``
    (표시 없는 지금 줄) 그대로. 줄을 만드는 곳은 여기 하나다."""
    make = getattr(born_links, "ai_line", None)
    return make(OUT, kind, key) if make is not None else plain


def file_born(session: Any, source: OpenSource, kind: str, key: str, *, wanted_auto: bool) -> str:
    """승인 대기 만들기 카드에 잇기 하나를 딸린 줄(``link_to:``)로 붙인다(커밋) — ``born`` (붙임) · 막은 까닭 코드.

    바로 넣을 수 있던 잇기(``wanted_auto``)만 붙인다 — 카드를 승인하면 딸린 줄이 사람이 승인한 길로 그대로 들어가므로, AI 만 말한
    것 · 글자 맞춤만 있는 것 · 공정 단계는 사장님이 보지 못한 채 들어가지 않게 붙이지 않는다(``born_held``). 카드를 잠가 다시 읽어
    닫혔거나(``born_gone``) 그 사이 근거 · 값이 바뀌었으면(``born_changed`` — 누가 보고 고치는 중일 수 있다) 붙이지 않는다."""
    if not wanted_auto:
        return "born_held"
    row = session.get(BrainChange, source.change_id, populate_existing=True, with_for_update=True)
    if (row is None or row.status != CHANGE_OPEN or row.op != OP_CREATE or row.item_key != source.item_key
            or current_object(session, source.item_key) is not None):
        session.rollback()
        return "born_gone"
    old = [e for e in (row.evidence or []) if isinstance(e, str)]
    if old != source.evidence or row.fields != source.fields or row.base_version != source.base_version:
        session.rollback()
        return "born_changed"
    lines, _dropped = vet_links(session, row.item_key, row.item_type, [(OUT, kind, key)], taken=len(old))
    if not lines:
        session.rollback()
        return "born_vet"
    row.evidence = [*old, *(born_line(kind, key, line) for line in lines)]
    flag_modified(row, "evidence")
    session.commit()
    source.evidence = list(row.evidence)
    source.link_to.add((kind, key))
    return "born"
