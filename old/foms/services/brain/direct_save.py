"""사장님 바로 저장(2026-12-08) — 지식 카드에서 사장님이 고친 글은 승인 대기를 거치지 않고 같은 승인 함수로 바로 반영한다.

직원 · AI 제안은 글 관문(개인정보 꼴 · 한자 · 숫자 출처)에 걸려도 기록만 하고 사장님이 승인 대기 카드에서 본다. 바로 저장은 그
카드를 건너뛰므로 같은 관문을 먼저 돌려, 걸리면 **아무것도 쓰지 않고** 걸린 까닭을 돌려준다. 화면이 그것을 보이고 사장님이
[그래도 저장]을 누르면(``ack``) 반영한다 — 질문 카드 답의 금액 알림(:mod:`.question_answer`)과 같은 두 번 누르기이고 막지는
않는다(승인 대기 카드에서도 사장님은 관문이 걸린 글을 승인할 수 있다). 저장한 것은 :data:`.constants.DIRECT_ACTION` 으로 남아
승인 결정 숫자(:mod:`.metrics`)에 섞이지 않는다. 커밋은 호출자 몫이다.
"""

from __future__ import annotations

import datetime
from typing import Any, Callable

from foms.persistence.brain.models import BrainChange
from foms.services.brain.constants import DIRECT_ACTION
from foms.services.brain.decide import apply_decision, record_proposal
from foms.services.brain.gates import FAIL
from foms.services.brain.question_answer import MONEY_RE, calc_sourced
from foms.services.brain.review_rules import confirm_value
from foms.services.brain.store import current_object

#: 걸린 관문 → 사장님 말(차례 = 화면 차례).
GATE_WARNINGS: dict[str, str] = {
    "mask": "전화번호나 주소처럼 개인정보로 보이는 글이 있습니다.",
    "hanja": "한자가 들어 있습니다.",
    "numbers": "이 숫자가 어디서 왔는지 회사 지식에서 찾지 못했습니다.",
}
MONEY_WARNING = "이 지식의 금액은 견적 계산기에서 관리합니다. 여기에 금액을 적으면 계산기 값과 달라질 수 있습니다."
ASK_GATE = "direct_gate"
ASK_MESSAGE = "저장하기 전에 아래 내용을 확인해 주세요. 그래도 저장하려면 [그래도 저장]을 눌러 주세요."


def warnings_of(session: Any, change: BrainChange) -> list[str]:
    """바로 저장 전에 사장님께 보일 경고 — 걸린 글 관문 + 계산기가 원본인 지식에 적은 금액(:func:`.question_answer.calc_sourced`)."""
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

    권한 · 기준 판 · 등급 B 확인은 :func:`.decide.apply_decision` 이 그대로 본다. 확인 값은 사장님이 저장 화면에서 직접 적어 보낸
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
