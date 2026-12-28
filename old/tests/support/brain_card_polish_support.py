"""카드 다듬기 시험 재료(설계 글 ``docs/specs/2026-11-29-brain-card-polish_SPEC.md`` 7절) — 합성 사람 · 합성 지식 · 합성 상담 글만.

손으로 꾸민 합성 이름 · 글(금액 · 손님 이름 · 직원 이름 · 회사 지식 글 없음 · 숫자 없음 · 네트워크 0).

- 지식: 가격 규칙 ``RULE``(라홈 — 글에 「합성 슬라이딩장」 · 「합성 여닫이장」 이름이 그대로 있다) · 정책 ``POLICY``(글에 대상 이름
  없음) · 제품 라인 ``SLIDE`` · ``SWING`` · ``HAUD_LINE``(하우드) · 공정 단계 ``STEP`` · ``MEASURE``.
- ⑥ 연결 제안(옮기기 묶음): ``RULE → SLIDE`` 적용 · ``POLICY → STEP`` 공정 단계.
- 측정 계정(``claude_master``) · 사장님(ADMIN) · 상담팀장(MANAGER CS).
"""

from __future__ import annotations

import datetime
from typing import Any, Optional

from foms.services.brain.apply import apply_change
from foms.services.brain.proposals import IMPORT_PROPOSER, propose_link
from models import CsAgentTurn
from tests.support.brain_merge_support import lahom
from tests.support.brain_screen_support import people
from tests.support.brain_support import NOW, REASON, create, person

RULE, POLICY, FACT = "lahom/cp-rule-height", "lahom/cp-policy-visit", "lahom/cp-fact-door"
SLIDE, SWING, HAUD_LINE = "lahom/cp-slide", "lahom/cp-swing", "haud/cp-haud-line"
STEP, MEASURE = "process_step/cp-install", "process_step/cp-measure"
RULE_TEXT = "합성 슬라이딩장은 천장이 높으면 높이 추가가 붙어요. 합성 여닫이장은 따로 봐요."
LATER = NOW + datetime.timedelta(minutes=5)
#: 11-13 한국 날 10시(UTC 01시) — 측정 계정이 대신 승인한 날.
RECHECK_AT = datetime.datetime(2026, 11, 13, 1, 0)


def polish_world(session: Any) -> dict[str, Any]:
    """사람 + 지식(커밋 안 함 — 부르는 쪽이 커밋) — ``{"people", "admin", "cs", "measure"}``."""
    who = people(session)
    admin = who["admin"]
    measure = person(session, "claude_master")
    lahom(session, admin, RULE, item_type="price_rule", name="합성 높이 추가비", text=RULE_TEXT, checked_at="2026-11-01")
    lahom(session, admin, POLICY, item_type="policy", name="합성 실측 다음 날 연락", text="합성 실측이 끝나면 다음 날 연락해요.",
          checked_at="2026-11-01")
    create(session, admin, SLIDE, name="합성 슬라이딩장", brand="LAHOM")
    create(session, admin, SWING, name="합성 여닫이장", brand="LAHOM")
    create(session, admin, HAUD_LINE, name="합성 하우드장", brand="HAUD")
    create(session, admin, STEP, item_type="process_step", name="합성 시공",
           payload={"erp_stage": "CONSTRUCTION", "step_order": 5})
    create(session, admin, MEASURE, item_type="process_step", name="합성 실측",
           payload={"erp_stage": "MEASURE", "step_order": 2})
    return {"people": who, "admin": admin, "cs": who["cs_mgr"], "measure": measure}


def rule_link(session: Any, kind: str, start: str, end: str, *, now: datetime.datetime = NOW,
              evidence: Optional[list[str]] = None) -> Any:
    """옮기기 묶음의 ⑥ 연결 더하기 제안(열린 채)."""
    return propose_link(session, op="link_add", kind=kind, from_key=start, to_key=end, reason=f"밤 배우기 이어 붙이기 — {REASON}",
                        proposer=IMPORT_PROPOSER, evidence=list(evidence or []), now=now)


def approved_link(session: Any, actor: Any, kind: str, start: str, end: str, *, at: datetime.datetime = RECHECK_AT) -> Any:
    """⑥ 연결 제안을 ``actor`` 가 ``at`` 에 승인(측정 계정 11-13 대신 승인 꼴)."""
    change = rule_link(session, kind, start, end, now=at - datetime.timedelta(hours=1))
    apply_change(session, change.id, actor=actor, now=at)
    return change


def recheck_card(session: Any, measure: Any, kind: str = "applies_to", start: str = RULE, end: str = SLIDE,
                 *, now: datetime.datetime = LATER) -> Any:
    """측정 계정이 11-13 에 승인한 연결 하나 → 다시 보기 카드 한 장(열린 빼기 제안)."""
    from sqlalchemy import select

    from foms.persistence.brain.models import BrainChange
    from foms.services.brain.link_recheck import run_recheck

    approved_link(session, measure, kind, start, end)
    session.commit()
    run_recheck(session, now=now, measure=[measure.id], apply=True)
    return session.scalars(select(BrainChange).where(BrainChange.action == "link_recheck", BrainChange.link_to == end)
                           .order_by(BrainChange.id.desc())).first()


def case_turn(session: Any, *, staff: str = "", question: str = "") -> int:
    """합성 상담 차례 한 줄(가린 글 칸만) — 번호."""
    row = CsAgentTurn(brand="LAHOM", chat_id="synth-chat", last_user_message_id=f"synth-{len(staff)}-{len(question)}",
                      state="stored", staff_reply_masked=staff or None, masked_question=question or None)
    session.add(row)
    session.flush()
    return int(row.id)
