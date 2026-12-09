"""묶음 · 결정 기록 카드 — 이을 것 · 못 잇는 것 · 카드 만들기 · 금액 자리(설계 글 ``docs/specs/2026-11-29-brain-cq-ruler_SPEC.md``
3단계 · 5.4 — 합치기 카드 꼴을 빌림).

카드 한 장 = **새 항목 하나 만들기 제안 줄**(``op = create`` · 액션 :data:`.constants.GROUP_ACTION` · :data:`.constants.DECISION_ACTION`)
+ 승인 때 그 항목에 닿는 연결 여럿(:mod:`.bundle_apply` — 한 저장점). 이을 연결은 저장하지 않는다 — 카드를 그릴 때와 승인할 때 같은
함수 :func:`bundle_plan` 으로 다시 센다.

- **묶음(위 항목)**: 종류 옵션 · 키 ``option/group-<계산기 묶음 id>`` · 옵션 갈래 ``group`` · 값 정본 없음 · 브랜드 공통. 아래 옵션은
  늘 "값 정본이 그 계산기 묶음(``calc:option/<id>:…``)을 가리키는 사용 중 옵션"(묶음 옵션 빼고)이고 ``broader`` 로 잇는다.
- **결정 기록**: 사장님 결정 · 브랜드 라홈 · 보기 범위 '관리자'(사장님 · 관리자만 — 9절 질문 10) · 근거 줄 ``link:decided_by:<키>`` 의
  지식이 ``decided_by`` 로 이 결정에 닿는다. 글은 사장님 말씀 그대로이고 금액 자리는 '〔금액〕'(:func:`mask_amounts` — 9절 질문 9).
- **못 잇는 것 — 까닭**: 없음 · 은퇴(``retired``) · 하우드(``brand``) · 열린 제안(``open``) · 이미 이어짐(``already``) · 규칙(``rule`` —
  허용 짝 · 개수 상한 · 근거 종류 끝 · 맞서는 짝 · 고리). 손대지 않고 카드에 보인다.
- 에이전트 관문 셋(돈 드는 판정)은 돌리지 않는다 — 사장님이 직접 본다(합치기 카드와 같다). 글 관문은 가림 · 한자를 막고, 숫자 출처는
  사장님 말씀 그 줄 자신이다.
커밋은 호출자 몫이다(``flush`` 만).
"""

from __future__ import annotations

import datetime
import re
import types
from dataclasses import dataclass, field
from typing import Any, Optional, Sequence

from sqlalchemy import func, or_, select, update

from foms.persistence.brain.models import BrainChange, BrainLink, BrainObject
from foms.services.brain.constants import (
    BRAND_COMMON, CHANGE_EXPIRED, CHANGE_OPEN, CQ_PROPOSER, DECISION_ACTION, GRADE_B, GRADE_B_LIGHT, GROUP_ACTION, GROUP_KEY_HEAD, LAYER_COMMON, LINK_OPS,
    MAX_EVIDENCE, MAX_REASON, OBJECT_OPS, SCOPE_ADMIN, SCOPE_ALL, STATUS_ACTIVE, cardinality, link_allowed,
)
from foms.services.brain.errors import BrainGateError, BrainOpenProposalError, BrainShapeError, BrainTargetError
from foms.services.brain.gates import FAIL, key_problems, object_problems, payload_gates, text_gates
from foms.services.brain.link_rules import creates_cycle, end_problem, opposed_exists
from foms.services.brain.proposals import Proposer, _insert, propose_link
from foms.services.brain.quality import out_degree
from foms.services.brain.store import (
    OBJECT_FIELDS, current_link, current_object, in_force, is_current, kst_day, not_group,
)
from foms.services.datetime_kst import now_utc_naive
from models import SecurityLog

__all__ = ["AMOUNT_TAIL", "BUNDLE_OF", "CQ", "LINK_REF", "PROPOSER", "Plan", "bundle_plan", "cards_today", "has_amount",
           "link_refs", "mask_amounts", "propose_cq_link", "propose_decision", "propose_group", "withdraw"]

PROPOSER, LINK_REF, BUNDLE_OF = CQ_PROPOSER, "link:", "bundle_of:"
GROUP_KIND, DECIDED = "broader", "decided_by"
#: 결정 기록이 잇는 브랜드(하우드는 멈춤 — D317) · 하루 카드 셈의 한국 시각 차.
LINK_BRANDS = frozenset({"LAHOM", BRAND_COMMON})
_KST = datetime.timedelta(hours=9)
AMOUNT_MARK = "〔금액〕"
#: 거둔 카드에 남기는 닫은 액션 이름(:func:`withdraw`).
WITHDRAWN = "withdraw"
AMOUNT_TAIL = "금액은 이어진 가격 규칙 · 계산기가 정본이에요."
#: 금액 꼴(원 · 만원 · 천원 · 억 · 만 · 퍼센트 · 천 단위 쉼표 숫자). 치수(mm · cm) · 날짜 · 맨 숫자는 그대로 둔다.
_AMOUNT = re.compile(r"\d[\d,]*(?:\.\d+)?\s*(?:[만천억]\s*원|원|만(?![가-힣])|%|퍼센트)|\d{1,3}(?:,\d{3})+(?![\d.])")
_NOT_RUN = {"conflict": "not_run", "evidence": "not_run", "eval": "unavailable"}
#: 카드를 낸 이 — 이름은 ``agent:brain_cq`` 라 AI 카드로 보이고(주 상한 밖), 사장님이 한 장씩 보는 카드라 돈 드는 판정 관문은
#: 돌리지 않는다(합치기 카드와 같은 까닭 — ``agent`` 표시를 끈 제안한 이).
CQ = Proposer(CQ_PROPOSER)


def mask_amounts(text: str) -> str:
    """사장님 말씀 한 줄 → 금액 자리를 '〔금액〕'으로, 바꾼 것이 있으면 끝에 :data:`AMOUNT_TAIL`(9절 질문 9 · D179)."""
    masked = _AMOUNT.sub(AMOUNT_MARK, text or "").strip()
    return f"{masked} {AMOUNT_TAIL}" if masked != (text or "").strip() else masked


def has_amount(text: Optional[str]) -> bool:
    """금액 꼴이 남아 있나(결정 기록 글에 금액을 두지 않는다)."""
    return bool(_AMOUNT.search(text or ""))


def link_refs(evidence: Any) -> list[tuple[str, str]]:
    """근거 줄 ``link:<종류>:<시작 키>`` → (종류, 시작 키) 목록(꼴이 틀린 줄은 뺀다)."""
    out = []
    for line in evidence or []:
        if isinstance(line, str) and line.startswith(LINK_REF):
            kind, _sep, key = line[len(LINK_REF):].partition(":")
            if kind and key:
                out.append((kind, key))
    return out


@dataclass
class Plan:
    """이을 것(종류, 시작 키) · 못 잇는 것(종류, 시작 키, 까닭 코드)."""

    links: list[tuple[str, str]] = field(default_factory=list)
    held: list[tuple[str, str, str]] = field(default_factory=list)


def calc_group_id(key: Optional[str]) -> Optional[int]:
    """묶음 키 → 계산기 묶음 id(꼴이 아니면 ``None``)."""
    tail = str(key or "")[len(GROUP_KEY_HEAD):] if str(key or "").startswith(GROUP_KEY_HEAD) else ""
    return int(tail) if tail.isdigit() else None


def group_children(session: Any, calc_id: int, today: datetime.date) -> list[str]:
    """그 계산기 묶음의 아래 옵션 — 값 정본이 ``calc:option/<id>:…`` 인 사용 중 옵션(묶음 옵션 빼고, 키 순)."""
    rows = session.execute(select(BrainLink.from_key).join(BrainObject, BrainObject.item_key == BrainLink.from_key).where(
        BrainLink.kind == "value_from", BrainLink.to_key.like(f"calc:option/{int(calc_id)}:%"), is_current(BrainLink),
        in_force(BrainLink, today), is_current(BrainObject), BrainObject.item_type == "option",
        BrainObject.status == STATUS_ACTIVE, in_force(BrainObject, today), not_group(BrainObject))).scalars()
    return sorted(set(rows))


def _wanted(session: Any, card: Any, today: datetime.date) -> list[tuple[str, str]]:
    """카드가 이을 (종류, 시작 키) — 묶음은 아래 옵션을 다시 세고, 결정 기록은 근거 줄."""
    if card.action == GROUP_ACTION:
        calc_id = calc_group_id(card.item_key)
        return [(GROUP_KIND, key) for key in group_children(session, calc_id, today)] if calc_id is not None else []
    return list(dict.fromkeys((kind, key) for kind, key in link_refs(card.evidence) if kind == DECIDED))


def _open(session: Any, keys: Sequence[str], card_id: Optional[int]) -> set[str]:
    """열린 제안이 닿은 시작 지식(항목 동작 · 그 지식에서 나가거나 들어오는 연결 — 이 카드 빼고)."""
    if not keys:
        return set()
    rows = session.execute(select(BrainChange.op, BrainChange.item_key, BrainChange.link_from, BrainChange.link_to).where(
        BrainChange.status == CHANGE_OPEN, BrainChange.id != (card_id or 0), or_(
            BrainChange.item_key.in_(keys), BrainChange.link_from.in_(keys), BrainChange.link_to.in_(keys)))).all()
    hit: set[str] = set()
    for op, item, start, end in rows:
        hit.update(k for k in ((item,) if op in OBJECT_OPS else (start, end) if op in LINK_OPS else ()) if k in keys)
    return hit


def _rule_ok(session: Any, start: Any, kind: str, end_key: str, end_type: str, today: datetime.date) -> bool:
    """반영 동작의 링크 더하기 검사(허용 짝 · 개수 상한 · 근거 종류 끝 · 맞서는 짝 · 고리)를 지나나."""
    if not link_allowed(start.item_type, kind, end_type):
        return False
    high = cardinality(start.item_type, kind, start.payload)[1]
    if high is not None and out_degree(session, start.item_key, kind, today) >= high:
        return False
    return not (end_problem(start.item_type, start.payload, kind, end_type)
                or opposed_exists(session, kind, start.item_key, end_key, today)
                or creates_cycle(session, kind, start.item_key, end_key, today))


def bundle_plan(session: Any, card: Any, today: datetime.date) -> Plan:
    """그 카드의 이을 것 · 못 잇는 것(모듈 설명) — 그릴 때 · 승인할 때 같은 함수."""
    plan = Plan()
    wanted = _wanted(session, card, today)
    busy = _open(session, sorted({key for _k, key in wanted}), getattr(card, "id", None))
    for kind, key in wanted:
        start = current_object(session, key)
        if start is None or start.status != STATUS_ACTIVE:
            reason = "retired"
        elif start.brand not in LINK_BRANDS:
            reason = "brand"
        elif key in busy:
            reason = "open"
        elif current_link(session, kind, key, card.item_key) is not None:
            reason = "already"
        elif not _rule_ok(session, start, kind, card.item_key, card.item_type, today):
            reason = "rule"
        else:
            plan.links.append((kind, key))
            continue
        plan.held.append((kind, key, reason))
    return plan


def cards_today(session: Any, now: datetime.datetime) -> int:
    """그날(한국 날) 능력 질문 정리가 올린 카드 수 — 되채우기 스크립트와 하루 몫을 나눠 쓴다(설계 글 4단계 · 9절 질문 11).
    거둔 카드(:func:`withdraw` — 사장님이 보지 않은 카드)는 세지 않는다."""
    start = datetime.datetime.combine(kst_day(now), datetime.time()) - _KST
    return int(session.execute(select(func.count(BrainChange.id)).where(
        BrainChange.proposed_by == PROPOSER, BrainChange.created_at >= start,
        func.coalesce(BrainChange.decided_action, "") != WITHDRAWN)).scalar() or 0)


def withdraw(session: Any, *, now: datetime.datetime, apply: bool = False) -> dict[str, Any]:
    """열린 능력 질문 정리 카드를 모두 '기간 끝남 · withdraw' 로 닫는다(되돌리기 — 다시 보기 카드 거두기와 같은 꼴). 반영 · 거절된
    카드는 손대지 않는다. 수만 돌려준다."""
    ids = list(session.execute(select(BrainChange.id).where(
        BrainChange.proposed_by == PROPOSER, BrainChange.status == CHANGE_OPEN)).scalars())
    if apply and ids:
        session.execute(update(BrainChange).where(BrainChange.id.in_(ids)).values(
            status=CHANGE_EXPIRED, decided_at=now, decided_action=WITHDRAWN).execution_options(synchronize_session="fetch"))
        session.add(SecurityLog(user_id=None, action="BRAIN_WITHDRAW", target_type="brain_change", target_id=None,
                                timestamp=now, message=f"BRAIN_WITHDRAW count={len(ids)} proposer={PROPOSER}",
                                detail={"count": len(ids), "proposer": PROPOSER}))
        session.commit()
    return {"applied": bool(apply), "withdrawn": len(ids)}


def _card(session: Any, *, action: str, key: str, brand: str, item_type: str, values: dict[str, Any],
          evidence: list[str], reason: str, now: datetime.datetime) -> BrainChange:
    """카드 한 줄(만들기 제안) — 꼴 · 글 관문(가림 · 한자) · 겹침 · 이을 것 하나 이상을 보고 넣는다."""
    if not isinstance(reason, str) or not reason.strip() or len(reason) > MAX_REASON or len(evidence) > MAX_EVIDENCE:
        raise BrainShapeError([f"reason · evidence: 까닭 1 ~ {MAX_REASON}자 · 근거 {MAX_EVIDENCE}줄 안"])
    values = {**dict.fromkeys(OBJECT_FIELDS), **values}
    problems = key_problems(key) + object_problems({**values, "confidence": "observed"}, brand=brand,
                                                   layer=LAYER_COMMON, item_type=item_type)
    if problems:
        raise BrainShapeError(problems)
    if current_object(session, key) is not None:
        raise BrainTargetError(f"이미 지금 판이 있는 키다: {key}")
    if session.execute(select(BrainChange.id).where(BrainChange.status == CHANGE_OPEN, BrainChange.item_key == key)
                       .limit(1)).first() is not None:
        raise BrainOpenProposalError("그 키에 승인을 기다리는 카드가 있다")
    gates = {**text_gates([values.get("name"), values.get("text")], values.get("text") or ""),
             **payload_gates(values.get("payload"))}
    failed = [name for name, value in gates.items() if value == FAIL]
    if failed:
        raise BrainGateError(failed)
    probe = types.SimpleNamespace(id=None, action=action, item_key=key, item_type=item_type, evidence=evidence)
    if not bundle_plan(session, probe, kst_day(now)).links:
        raise BrainTargetError("이을 지식이 하나도 없다")
    return _insert(session, now=now, op="create", item_key=key, brand=brand, layer=LAYER_COMMON, item_type=item_type,
                   fields={n: {"before": None, "after": v} for n, v in values.items() if v is not None},
                   reason=reason.strip(), evidence=evidence, gates={"form": "pass", **gates, **_NOT_RUN},
                   grade=GRADE_B, proposed_by=PROPOSER, action=action)


def propose_group(session: Any, *, calc_id: int, label: str, reason: str,
                  now: Optional[datetime.datetime] = None) -> BrainChange:
    """묶음 카드 하나 — 계산기 묶음 ``calc_id``(이름 ``label``). 근거 줄은 지금 아래 옵션(승인 때 다시 센다)."""
    now = now or now_utc_naive()
    name = " ".join(str(label or "").split())[:60]
    if not isinstance(calc_id, int) or isinstance(calc_id, bool) or calc_id <= 0 or not name:
        raise BrainShapeError(["calc_id · label: 계산기 묶음 번호와 이름이 있어야 한다"])
    key = f"{GROUP_KEY_HEAD}{calc_id}"
    children = group_children(session, calc_id, kst_day(now))
    values = {"name": name, "text": f"{name} — 견적 계산기 옵션 묶음(값은 아래 옵션 · 계산기가 정본)", "status": STATUS_ACTIVE,
              "visibility": SCOPE_ALL, "checked_at": kst_day(now).isoformat(),
              "payload": {"pref_label": name, "category": name, "option_kind": "group"}}
    return _card(session, action=GROUP_ACTION, key=key, brand=BRAND_COMMON, item_type="option", values=values,
                 evidence=[f"{LINK_REF}{GROUP_KIND}:{k}" for k in children][:MAX_EVIDENCE], reason=reason, now=now)


def propose_decision(session: Any, *, key: str, name: str, said: str, decision_no: str, decided_on: str,
                     links: Sequence[str], reason: str, now: Optional[datetime.datetime] = None) -> BrainChange:
    """결정 기록 카드 하나 — 사장님 말씀 ``said``(금액 자리는 이미 비운 글 — 남아 있으면 막는다) · 이을 지식 ``links``."""
    now = now or now_utc_naive()
    text = " ".join(str(said or "").split())
    if has_amount(text):
        raise BrainShapeError(["text: 결정 기록 글에 금액을 두지 않는다 — 금액 자리는 〔금액〕"])
    keys = [k for k in dict.fromkeys(links or []) if isinstance(k, str) and k]
    values = {"name": " ".join(str(name or "").split())[:200], "text": text, "status": STATUS_ACTIVE,
              "visibility": SCOPE_ADMIN, "valid_from": decided_on, "evidence_kind": "decision",
              "evidence_ref": decision_no, "payload": {"decision_no": decision_no, "decided_on": decided_on}}
    return _card(session, action=DECISION_ACTION, key=key, brand="LAHOM", item_type="owner_decision", values=values,
                 evidence=[f"{LINK_REF}{DECIDED}:{k}" for k in keys], reason=reason, now=now)


def open_link_card(session: Any, kind: str, start: str, end: str) -> bool:
    """같은 짝 열린 연결 더하기 제안이 있나(다시 돌려도 겹치지 않게)."""
    return session.execute(select(BrainChange.id).where(
        BrainChange.status == CHANGE_OPEN, BrainChange.op == "link_add", BrainChange.link_kind == kind,
        BrainChange.link_from == start, BrainChange.link_to == end).limit(1)).first() is not None


def propose_cq_link(session: Any, *, kind: str, start: str, end: str, evidence: Sequence[str], reason: str,
                    now: Optional[datetime.datetime] = None) -> BrainChange:
    """'필요' · 옛 결정 잇기 카드 하나(보통 연결 카드 — ② 한 장씩 · D203). 근거 ``item:<키>`` 글이 근거 한 줄 · 고를 곳 재료다.

    Raises:
        BrainOpenProposalError(시작 지식 · 같은 짝에 열린 제안) · 연결 제안의 오류(허용 짝 · 이미 있음 · 규칙).
    """
    if _open(session, [start], None) or open_link_card(session, kind, start, end):
        raise BrainOpenProposalError("시작 지식에 승인을 기다리는 제안이 있다")
    return propose_link(session, op="link_add", kind=kind, from_key=start, to_key=end, reason=reason, proposer=CQ,
                        evidence=list(evidence), grade=GRADE_B_LIGHT, now=now or now_utc_naive())
