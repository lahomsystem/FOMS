"""승인자 바로 저장 — 지식 카드에서 승인자이 고친 글은 승인 대기를 거치지 않고 같은 승인 함수로 바로 반영한다."""

from __future__ import annotations

import datetime
from typing import Any, Callable

from foms.areas.knowledge.service.inbox.decide import apply_decision, record_proposal
from foms.areas.knowledge.service.inbox.question_answer import MONEY_RE, calc_sourced
from foms.areas.knowledge.service.inbox.review_rules import confirm_value
from foms.areas.knowledge.service.items.constants import DIRECT_ACTION
from foms.areas.knowledge.service.items.store import current_object
from foms.areas.knowledge.service.propose.gates import FAIL
from foms.persistence.brain.models import BrainChange

#: 걸린 관문 → 관리자 말(차례 = 화면 차례).
GATE_WARNINGS: dict[str, str] = {
    "mask": "전화번호나 주소처럼 개인정보로 보이는 글이 있습니다.",
    "hanja": "한자가 들어 있습니다.",
    "numbers": "이 숫자가 어디서 왔는지 회사 지식에서 찾지 못했습니다.",
}
MONEY_WARNING = "이 지식의 금액은 견적 계산기에서 관리합니다. 여기에 금액을 적으면 계산기 값과 달라질 수 있습니다."
ASK_GATE = "direct_gate"
ASK_MESSAGE = "저장하기 전에 아래 내용을 확인해 주세요. 그래도 저장하려면 [그래도 저장]을 눌러 주세요."


def warnings_of(session: Any, change: BrainChange) -> list[str]:
    """바로 저장 전에 관리자에게 보일 경고 — 걸린 글 관문 + 계산기가 원본인 지식에 적은 금액(:func:`.question_answer.calc_sourced`)."""
    gates = change.gates or {}
    out = [text for name, text in GATE_WARNINGS.items() if gates.get(name) == FAIL]
    fields = change.fields or {}
    texts = [(fields.get(name) or {}).get("after") for name in ("name", "text") if name in fields]
    row = current_object(session, change.item_key)
    if row is not None and any(isinstance(t, str) and MONEY_RE.search(t) for t in texts) and calc_sourced(session, row):
        out.append(MONEY_WARNING)
    return out


def save_directly(session: Any, actor: Any, make: Callable[[], BrainChange], *, ack: bool,
                  now: datetime.datetime) -> dict[str, Any]:
    """제안을 만들고(``make``) 경고가 없거나 ``ack`` 면 같은 승인 함수로 바로 반영한다. 경고가 있고 ``ack`` 가 없으면 제안 줄도
    남기지 않고(저장점을 되돌린다) ``{"applied": False, "ask", "warnings", "message"}`` 를 돌려준다.

    권한 · 기준 판 · 등급 B 확인은 :func:`.decide.apply_decision` 이 그대로 본다. 확인 값은 관리자가 저장 화면에서 직접 적어 보낸
    새 값이다(:func:`.review_rules.confirm_value`).
    """
    point = session.begin_nested()
    change = make()
    found = warnings_of(session, change)
    if found and not ack:
        point.rollback()
        return {"applied": False, "ask": ASK_GATE, "warnings": found, "message": ASK_MESSAGE}
    record_proposal(session, change, actor_id=int(getattr(actor, "id", 0) or 0), now=now)
    point.commit()
    field, value = confirm_value(change.op, change.fields, change.item_type)
    result = apply_decision(session, change.id, actor=actor, base_version=change.base_version,
                            confirm={"field": field, "value": value}, now=now, direct=True)
    return {"change_id": change.id, "op": change.op, "grade": change.grade, "action": DIRECT_ACTION, "applied": True,
            "version": result.version, "release": result.release_no, "message": "저장했습니다."}
