"""승인 대기 카드 근거 한 줄 · 고를 곳 · 다시 보기 재료(설계 글 ``docs/specs/2026-11-29-brain-card-polish_SPEC.md`` 2단계 2 · 3 ·
3단계 3) — 읽기만. 카드 모두에 대해 한 번에 읽는다(카드마다 따로 읽지 않는다 — 질의 수가 카드 수와 상관없다).

**근거 한 줄**(``proof: {from, text}``) 고르는 차례:

- ㉮ ``case`` — 제안 근거 ``case:<번호>`` 의 가린 직원 답 · 가린 손님 말에서 대상 이름(이름 · 한글 이름 · 다른 이름, 띄어쓰기 뺀
  꼴)이 든 문장 하나. 연결이 아닌 카드는 제안 글과 낱말이 가장 많이 겹치는 문장(둘 넘게 겹칠 때만).
- ㉯ ``item`` — (연결) 시작 지식 글, 그다음 제안 근거에 적힌 지식 글(``item:<키>`` — 설계 글 2026-11-29-brain-cq-ruler 3단계 6)에서
  대상 이름이 든 문장 하나.
- ㉰ ``none`` — (연결) 둘 다 없으면 "「시작」 글에는 「끝」 이야기가 없습니다…"(:data:`NAMELESS_KINDS` 는 줄 없음 · 두 글이
  다 있어 ``glance`` 로 나란히 보이면 줄 없음).
- ``glance`` — (연결) 두 지식 글 앞 :data:`GLANCE_MAX` 자(``{"from", "to"}``).
- :data:`PROOF_MAX` 자에서 자르고 이름 앞뒤를 남긴다. 보이기 직전에 가림 · 한자 관문을 한 번 더 — 걸린 문장은 고르지 않는다.
  바깥 자리(계산기 · 설정) 끝은 줄이 없다.

**고를 곳**(``choices`` — :func:`link_choices`, ⑥ 연결 · 다시 보기 카드 · 능력 질문 정리가 낸 ② 연결 카드 · 사장님만): 시작 지식 글
(+ 근거 지식 글)에 이름이 나오는 다른 살아 있는 지식(묶음 옵션 빼고)
가운데 허용 짝 · 같은 브랜드나 공통 · 아직 안 이어짐 · 같은 짝 열린 제안 없음 · 은퇴 아님, 많아야 :data:`MAX_CHOICES`
(이름이 하나만 가리키는 것 먼저 → 긴 이름 먼저). 고르기(:mod:`.link_pick`)가 승인 때 같은 함수로 다시 센다.
"""

from __future__ import annotations

import datetime
import re
from dataclasses import dataclass, field
from typing import Any, Iterable, Optional, Sequence

from sqlalchemy import select

from foms.persistence.brain.models import BrainChange, BrainLink, BrainObject
from foms.services.brain.constants import (
    AUTO_RECHECK_MEANING, AUTO_RECHECK_TAG, BRAND_COMMON, CHANGE_OPEN, CQ_PROPOSER, IDENTITY_TYPES, LINK_OPS, OP_LINK_ADD,
    RECHECK_ACTION, STATUS_ACTIVE, link_allowed,
)
from foms.services.brain.gates import FAIL, text_gates
from foms.services.brain.inbox_bins import BIN_RULES, card_bin, change_ends
from foms.services.brain.labels import aliases_of, norm, pref_of
from foms.services.brain.quality import _labels as mention_labels
from foms.services.brain.store import in_force, is_current, kst_day, not_group
from models import CsAgentTurn

__all__ = ["Bits", "MAX_CHOICES", "PROOF_MAX", "card_bits", "link_choices", "pickable", "proof_of", "recheck_meaning"]

PROOF_MAX, MAX_CHOICES, MAX_CASES, MIN_OVERLAP, MIN_NAME = 80, 2, 5, 2, 2
CASE_REF, RECHECK_REF, ITEM_REF = "case:", "recheck_of:", "item:"
#: 시작 글에 끝 이름이 나올 까닭이 없는 연결 종류(문구 → 상황 · 단계 · 결정 · 관찰 · 새 결정).
NAMELESS_KINDS = frozenset({"answers", "at_step", "decided_by", "about", "evidence_of", "supersedes"})
GLANCE_MAX = 60
_SENTENCES = re.compile(r"(?<=[.!?])\s+|\n+")
_WORD = re.compile(r"[0-9A-Za-z가-힣]{2,}")


@dataclass
class Bits:
    """카드 재료(제안 번호 → 칸)와 차례용 연결 끝 유형(화면에 싣지 않는다)."""

    view: dict[int, dict[str, Any]] = field(default_factory=dict)
    end_types: dict[int, str] = field(default_factory=dict)


def _names(row: Any) -> list[str]:
    """대상 이름(띄어쓰기 뺀 꼴 · 2자 이상) — 긴 것 먼저."""
    names = {norm(n) for n in (row.name, pref_of(row.name or "", row.payload), *aliases_of(row.payload, hidden=False))}
    return sorted((n for n in names if len(n) >= MIN_NAME), key=lambda n: -len(n))


def _clean(sentence: str) -> Optional[str]:
    """보일 수 있는 문장(빈칸 하나로 · 가림 · 한자 관문을 지남) — 아니면 ``None``."""
    line = " ".join(sentence.split())
    gates = text_gates([line], "") if line else {"mask": FAIL}
    return line if line and gates["mask"] != FAIL and gates.get("hanja") != FAIL else None


def _sentences(texts: Iterable[Optional[str]]) -> list[str]:
    """글들 → 보일 수 있는 문장들(차례 그대로)."""
    out = []
    for text in texts:
        for part in _SENTENCES.split(text or ""):
            line = _clean(part)
            if line:
                out.append(line)
    return out


def _cut(sentence: str, name: str) -> str:
    """:data:`PROOF_MAX` 자 안으로 — 이름(띄어쓰기 뺀 꼴) 앞뒤를 남긴다."""
    if len(sentence) <= PROOF_MAX:
        return sentence
    spots = [i for i, ch in enumerate(sentence) if not ch.isspace()]
    at = norm(sentence).find(name) if name else -1
    if at < 0:
        return sentence[:PROOF_MAX - 1].rstrip() + "…"
    start, end = spots[at], spots[at + len(name) - 1] + 1
    room = PROOF_MAX - 2 - (end - start)
    left = max(0, start - max(0, room) // 2)
    right = min(len(sentence), left + PROOF_MAX - 2)
    left = max(0, right - (PROOF_MAX - 2))
    return ("…" if left else "") + sentence[left:right].strip() + ("…" if right < len(sentence) else "")


def _naming(sentences: Sequence[str], names: Sequence[str]) -> Optional[str]:
    """대상 이름이 든 첫 문장(이름 앞뒤를 남겨 자른 것)."""
    for sentence in sentences:
        plain = norm(sentence)
        hit = next((n for n in names if n in plain), None)
        if hit:
            return _cut(sentence, hit)
    return None


def _overlap(sentences: Sequence[str], text: str) -> Optional[str]:
    """제안 글과 낱말이 가장 많이 겹치는 문장(:data:`MIN_OVERLAP` 개 이상)."""
    words = set(_WORD.findall(text or ""))
    best, top = None, MIN_OVERLAP - 1
    for sentence in sentences:
        count = len(words & set(_WORD.findall(sentence)))
        if count > top:
            best, top = sentence, count
    return _cut(best, "") if best else None


def proof_of(change: Any, start: Any, target: Any, cases: Sequence[str],
             items: Sequence[str] = ()) -> Optional[dict[str, str]]:
    """근거 한 줄(모듈 설명) — 없으면 ``None``. ``start`` 는 그 항목(연결은 시작 지식) 지금 줄, ``target`` 은 연결 끝 지금 줄,
    ``items`` 는 제안 근거에 적힌 지식 글(``item:<키>``)."""
    case_lines = _sentences(cases)
    if change.op not in LINK_OPS:
        text = ((change.fields or {}).get("text") or {}).get("after") or (start.text if start is not None else "")
        found = _overlap(case_lines, text if isinstance(text, str) else "")
        return {"from": "case", "text": found} if found else None
    if target is None:
        return None
    names = _names(target)
    found = _naming(case_lines, names)
    if found:
        return {"from": "case", "text": found}
    found = _naming(_sentences([start.text if start is not None else "", *items]), names)
    if found:
        return {"from": "item", "text": found}
    if change.link_kind in NAMELESS_KINDS:  # 이름이 글에 나올 까닭이 없는 연결은 '이름 없음' 경고가 헛경고다
        return None
    name = pref_of(target.name or '', target.payload)
    mine = pref_of(start.name or '', start.payload) if start is not None else ""
    head = f"「{mine}」 글에는" if mine else "이 지식의 글에는"
    line = _clean(f"{head} 「{name}」 이야기가 없습니다. 둘이 정말 관계가 있는지 봐 주세요.")
    return {"from": "none", "text": line} if line else None


def recheck_meaning(day: datetime.date) -> str:
    """다시 보기 카드의 '승인의 뜻' 자리 한 줄."""
    return f"{day.month}월 {day.day}일에 Claude가 대리 승인한 연결입니다. 맞는 연결인지 확인해 주세요."


# ── 고를 곳 ──────────────────────────────────────────────────────────────
def _pool(session: Any, today: datetime.date) -> list[Any]:
    """고를 곳 후보 — 살아 있는 정체 지식 지금 줄(한 질의)."""
    return list(session.execute(select(BrainObject.item_key, BrainObject.item_type, BrainObject.brand, BrainObject.name,
                                       BrainObject.payload).where(
        is_current(BrainObject), BrainObject.status == STATUS_ACTIVE, BrainObject.item_type.in_(IDENTITY_TYPES),
        in_force(BrainObject, today), not_group(BrainObject))).all())


def _taken(session: Any, starts: Iterable[str]) -> set[tuple[str, str, str]]:
    """이미 이은 (종류, 시작, 끝) + 같은 짝 열린 더하기 제안(두 질의)."""
    wanted = sorted(set(starts))
    if not wanted:
        return set()
    links = session.execute(select(BrainLink.kind, BrainLink.from_key, BrainLink.to_key).where(
        is_current(BrainLink), BrainLink.from_key.in_(wanted))).all()
    opened = session.execute(select(BrainChange.link_kind, BrainChange.link_from, BrainChange.link_to).where(
        BrainChange.status == CHANGE_OPEN, BrainChange.op == OP_LINK_ADD, BrainChange.link_from.in_(wanted))).all()
    return {tuple(row) for row in [*links, *opened]}


def _labelled(pool: Sequence[Any]) -> tuple[list[tuple[Any, set[str]]], dict[str, set[str]]]:
    """후보마다 부르는 이름(띄어쓰기 뺀 꼴 · 3자 이상 — 밤 이어 붙이기 글자 맞춤과 같은 기준)과 이름 → 그 이름의 지식 키."""
    labelled = [(row, mention_labels(row)) for row in pool]
    owners: dict[str, set[str]] = {}
    for row, labels in labelled:
        for label in labels:
            owners.setdefault(label, set()).add(row.item_key)
    return labelled, owners


def _choices(change: Any, start: Any, named: tuple[list[tuple[Any, set[str]]], dict[str, set[str]]],
             taken: set[tuple[str, str, str]], items: Sequence[str] = ()) -> list[dict[str, str]]:
    """고를 곳(모듈 설명) — 많아야 :data:`MAX_CHOICES`. ``named`` 는 :func:`_labelled` 값(카드 모두가 한 번 센 것), ``items`` 는
    근거 지식 글(반통 → 내부구성 G · H 처럼 이름이 근거 글에만 있는 카드)."""
    text = " ".join(t for t in (start.text if start is not None else "", *items) if t)
    if start is None or not text:
        return []
    plain, (labelled, owners) = norm(text), named
    found = []
    for row, labels in labelled:
        said = [label for label in labels if label in plain]
        if (not said or row.item_key in (start.item_key, change.link_to)
                or not link_allowed(start.item_type, change.link_kind, row.item_type)
                or (row.brand != start.brand and BRAND_COMMON not in (row.brand, start.brand))
                or (change.link_kind, start.item_key, row.item_key) in taken):
            continue
        unique = any(len(owners[label]) == 1 for label in said)
        found.append(((not unique, -max(len(label) for label in said), row.item_key), row))
    return [{"key": row.item_key, "label": pref_of(row.name or "", row.payload), "type": row.item_type}
            for _rank, row in sorted(found, key=lambda pair: pair[0])[:MAX_CHOICES]]


def pickable(change: Any) -> bool:
    """고를 곳을 셀 카드 — ⑥ 규칙 잇기 연결 더하기 · 다시 보기 카드 · 능력 질문 정리가 낸 ② 연결 더하기 카드(필요 · 옛 결정 잇기)."""
    if change.op not in LINK_OPS:
        return False
    rules = card_bin(change.op, change.item_type, change.fields, change.link_kind, **change_ends(change)) == BIN_RULES
    return rules or (change.op == OP_LINK_ADD and getattr(change, "proposed_by", None) == CQ_PROPOSER)


def link_choices(session: Any, change: Any, start: Any, today: datetime.date) -> list[dict[str, str]]:
    """제안 하나의 고를 곳(고르기 승인 때 다시 센다 — 화면에 보인 것과 같은 함수)."""
    if not pickable(change):
        return []
    return _choices(change, start, _labelled(_pool(session, today)), _taken(session, [change.link_from]),
                    _item_texts(session, [change]).get(change.id, []))


# ── 카드 모두 ────────────────────────────────────────────────────────────
def _rows(session: Any, keys: Iterable[str]) -> dict[str, Any]:
    """키 → 지금 줄(한 질의)."""
    wanted = sorted({k for k in keys if k})
    rows = session.scalars(select(BrainObject).where(is_current(BrainObject), BrainObject.item_key.in_(wanted))) \
        if wanted else []
    return {row.item_key: row for row in rows}


def _item_texts(session: Any, changes: Sequence[Any]) -> dict[int, list[str]]:
    """제안 번호 → 근거 줄 ``item:<키>`` 지식의 지금 글(한 질의, 제안마다 앞 :data:`MAX_CASES` 곳)."""
    refs = {c.id: [e[len(ITEM_REF):] for e in (c.evidence or []) if isinstance(e, str) and e.startswith(ITEM_REF)][:MAX_CASES]
            for c in changes}
    rows = _rows(session, [key for keys in refs.values() for key in keys])
    return {cid: [rows[k].text for k in keys if k in rows and rows[k].text] for cid, keys in refs.items()}


def _cases(session: Any, changes: Sequence[Any]) -> dict[int, list[str]]:
    """제안 번호 → 근거 상담의 가린 직원 답 · 가린 손님 말(한 질의, 제안마다 앞 :data:`MAX_CASES` 곳)."""
    refs = {c.id: [int(e[len(CASE_REF):]) for e in (c.evidence or []) if isinstance(e, str) and e.startswith(CASE_REF)
                   and e[len(CASE_REF):].isdigit()][:MAX_CASES] for c in changes}
    ids = sorted({i for found in refs.values() for i in found})
    if not ids:
        return {}
    texts = {i: [s, q] for i, s, q in session.execute(select(
        CsAgentTurn.id, CsAgentTurn.staff_reply_masked, CsAgentTurn.masked_question).where(CsAgentTurn.id.in_(ids)))}
    return {cid: [t for i in found for t in texts.get(i, []) if t] for cid, found in refs.items()}


def _recheck_days(session: Any, changes: Sequence[Any]) -> dict[int, datetime.date]:
    """다시 보기 카드 → 그때 제안을 승인한 한국 날(한 질의)."""
    refs = {c.id: next((int(e[len(RECHECK_REF):]) for e in (c.evidence or []) if isinstance(e, str)
                        and e.startswith(RECHECK_REF) and e[len(RECHECK_REF):].isdigit()), None)
            for c in changes if c.action == RECHECK_ACTION}
    wanted = sorted({i for i in refs.values() if i is not None})
    found = dict(session.execute(select(BrainChange.id, BrainChange.decided_at).where(BrainChange.id.in_(wanted))).all()) \
        if wanted else {}
    return {cid: kst_day(found[i]) for cid, i in refs.items() if found.get(i) is not None}


def _front(row: Any) -> str:
    """지식 글 앞 :data:`GLANCE_MAX` 자(보일 수 없는 글 · 바깥 자리는 빈 글)."""
    line = _clean(getattr(row, "text", None) or "") if row is not None else None
    if not line:
        return ""
    return line if len(line) <= GLANCE_MAX else line[:GLANCE_MAX - 1].rstrip() + "…"


def _glance(start: Any, target: Any) -> Optional[dict[str, str]]:
    """연결 카드 '두 지식 글 나란히 보기' 재료 — ``{"from", "to"}``(둘 다 비면 ``None``)."""
    pair = {"from": _front(start), "to": _front(target)}
    return pair if pair["from"] or pair["to"] else None


def card_bits(session: Any, viewer: Any, rows: Sequence[tuple[Any, Any]], now: datetime.datetime) -> Bits:
    """카드 모두의 재료 — ``rows`` 는 (제안, 그 항목 지금 줄). 사장님에게만 고를 곳을 센다(고르기는 사장님만)."""
    changes = [change for change, _cur in rows]
    ends = _rows(session, [c.link_to for c in changes if c.op in LINK_OPS])
    cases = _cases(session, changes)
    picks = [(c, cur) for c, cur in rows if viewer.is_admin and pickable(c)]
    items = _item_texts(session, changes)
    named = _labelled(_pool(session, kst_day(now))) if picks else ([], {})
    taken = _taken(session, [c.link_from for c, _cur in picks]) if picks else set()
    days = _recheck_days(session, changes)
    out = Bits(end_types={c.id: ends[c.link_to].item_type for c in changes if c.op in LINK_OPS and c.link_to in ends})
    for change, cur in rows:
        bits: dict[str, Any] = {}
        proof = proof_of(change, cur, ends.get(change.link_to) if change.op in LINK_OPS else None,
                         cases.get(change.id, []), items.get(change.id, []))
        glance = _glance(cur, ends.get(change.link_to)) if change.op in LINK_OPS else None
        if glance:
            bits["glance"] = glance
        if proof and proof["from"] == "none":  # 화면에선 나란히 보기가 대신해 지워도, 가르기(:mod:`.sure`)는 '이름 없음'을 안다
            bits["no_name"] = True
        if proof and not (proof["from"] == "none" and glance and glance["from"] and glance["to"]):  # 나란히 보기가 대신한다
            bits["proof"] = proof
        if (change, cur) in picks:
            bits["choices"] = _choices(change, cur, named, taken, items.get(change.id, []))
        if change.id in days:
            meaning = AUTO_RECHECK_MEANING if AUTO_RECHECK_TAG in (change.evidence or []) else recheck_meaning(days[change.id])
            bits.update(recheck={"approved_on": days[change.id].isoformat()}, meaning=meaning)
        if bits:
            out.view[change.id] = bits
    return out
