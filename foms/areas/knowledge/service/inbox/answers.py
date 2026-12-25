"""③ 승인자이 정해 주실 것 — 질문 카드에 남는 승인자 답."""

from __future__ import annotations

import copy
from typing import Any, Mapping, Optional, Sequence

from sqlalchemy import and_, or_
from sqlalchemy.orm.attributes import flag_modified
from sqlalchemy.sql.elements import ColumnElement

from foms.areas.knowledge.service.items.constants import AGENT_WORK_TYPES, ANSWER_CODES, CHANGE_REJECTED, OP_CREATE
from foms.persistence.brain.models import BrainChange

__all__ = ["ANSWER_ACTION", "ANSWER_FIELD", "answered_about", "card_answer", "drop_answer", "keep_answer"]

#: 한 번에 저장 액션 이름(:mod:`.actions`) — 그 답으로 만든 지식 고침 제안의 ``action`` 칸에도 남는다.
ANSWER_ACTION = "answer_question"

#: 질문 카드 payload 칸('후') 안에서 관리자 답을 담는 칸 이름.
ANSWER_FIELD = "answer"


def answered_about(keys: Sequence[str]) -> ColumnElement[bool]:
    """답으로 닫힌 ③ 질문 카드 가운데 다룬 지식이 ``keys`` 안인 것(질의 조건) — 카드 payload 칸 ``target`` 또는 답 칸 ``key``.

    다시 연 카드(:func:`.decide.reopen_decision`)는 열려 있어 들지 않는다. 키는 payload 칸 JSON 경로로 읽는다(제안함 보기 범위와 같은
    꼴 — :mod:`.inbox`)."""
    wanted = [k for k in keys if isinstance(k, str) and k]
    target = BrainChange.fields[("payload", "after", "target")].as_string()
    answered = BrainChange.fields[("payload", "after", ANSWER_FIELD, "key")].as_string()
    return and_(BrainChange.status == CHANGE_REJECTED, BrainChange.op == OP_CREATE,
                BrainChange.item_type.in_(AGENT_WORK_TYPES), BrainChange.reject_code.in_(ANSWER_CODES),
                or_(target.in_(wanted), answered.in_(wanted)))


def card_answer(fields: Optional[Mapping[str, Any]]) -> dict[str, Any]:
    """질문 카드 줄 ``fields`` → 남긴 관리자 답(없으면 빈 dict — 한 번에 저장 앞에 닫힌 카드)."""
    payload = ((fields or {}).get("payload") or {}).get("after")
    answer = payload.get(ANSWER_FIELD) if isinstance(payload, dict) else None
    return dict(answer) if isinstance(answer, dict) else {}


def keep_answer(card: BrainChange, *, code: str, text: Optional[str], edit: Optional[int], key: Optional[str]) -> None:
    """질문 카드 줄에 관리자 답을 남긴다(payload 칸 '후' 값 — deepcopy → 고침 → 다시 넣기 → ``flag_modified``). flush 는 부르는 쪽."""
    fields = copy.deepcopy(card.fields or {})
    entry = fields.get("payload") if isinstance(fields.get("payload"), dict) else {"before": None, "after": {}}
    after = dict(entry.get("after") or {})
    after[ANSWER_FIELD] = {"code": code, "text": text or None, "edit": edit, "key": key}
    entry["after"] = after
    fields["payload"] = entry
    card.fields = fields
    flag_modified(card, "fields")


def drop_answer(card: BrainChange) -> None:
    """다시 연 질문 카드에서 남긴 답을 뺀다(없으면 그대로). flush 는 부르는 쪽."""
    if not card_answer(card.fields):
        return
    fields = copy.deepcopy(card.fields)
    fields["payload"]["after"].pop(ANSWER_FIELD, None)
    card.fields = fields
    flag_modified(card, "fields")
