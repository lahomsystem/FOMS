"""상담에서 배운 말을 더할 지식이 밤 배우기가 직접 고칠 수 없는 유형이면, 사람이 승인할 고침 제안을 대신 올린다.

- 대상(proposable): 지금 쓰이고 모두에게 보이는 기본 브랜드 지식 가운데 유형이 PROPOSE_TYPES 에 드는 것.
  사실 · 정책은 `handoff_learning.route` 가 직접 고친다. 여기 대상이 아니면 None 을 돌려주고 부르는 쪽이 이어서 처리한다.
- 제안 글: 지금 글 끝에 더할 문장만 붙인다. 문장은 가림 · 한자 · 숫자 검사를 통과해야 한다.
- 비슷한 안이 이미 있거나 그 지식에 열린 제안이 있으면 올리지 않는다.
- 승인: '배운 것 바로 반영'이 켜져 있어도 이 제안은 바로 반영하지 않는다(human_only).
"""

from __future__ import annotations

from typing import Any, Callable, NamedTuple, Optional

from foms.areas.assistant.service.handoff_learning.gates import _duplicate, _numbers_ok, _open_on
from foms.areas.assistant.service.handoff_learning.prompt import ITEM_TYPES
from foms.areas.assistant.service.send.reply import SEND_BRAND
from foms.services.brain.ai_gates import STUB_TYPES
from foms.services.brain.constants import COMMON_TYPES, SCOPE_ALL, STATUS_ACTIVE
from foms.services.brain.gates import FAIL, text_gates
from foms.services.brain.proposals import propose_update

__all__ = ["PROPOSED", "PROPOSE_TYPES", "Proposal", "human_only", "proposable", "propose_added"]

#: 셈 이름 — 더함 대상 고침 제안을 올림(사람 승인 대기).
PROPOSED = "placed_proposed"

#: 막지 않을 제안 길 관문(:data:`handoff_learning.route.SKIP` 와 같다 — 시험이 맞춘다).
SKIP = ("conflict",)

#: 고침 제안으로 올리는 대상 유형 — 공통 바탕 유형에서 넘김 학습이 고치는 유형(사실 · 정책)과 빈 설명 칸을 뺀 것.
PROPOSE_TYPES: frozenset[str] = frozenset(COMMON_TYPES) - {*ITEM_TYPES, *STUB_TYPES}
_HEAD = "넘긴 상담 배우기 · "


class Proposal(NamedTuple):
    """고침 제안 갈래 답 — (막힌 까닭 코드, 넣는 함수). 부르는 쪽은 이 꼴이면 :data:`PROPOSED` 로 센다."""

    code: Optional[str]
    make: Optional[Callable[[], Any]]


def proposable(row: Any) -> bool:
    """'더함' 대상을 고침 제안으로 올릴 항목인가 — 살아 있는 기본 브랜드 · 모두가 보는 항목이고 유형만 고칠 수 없는 것(모듈 설명)."""
    return (row is not None and row.status == STATUS_ACTIVE and row.brand == SEND_BRAND and row.visibility == SCOPE_ALL
            and row.item_type in PROPOSE_TYPES)


def human_only(change: Any) -> bool:
    """사람이 승인해야 하는 넘김 학습 제안인가 — 사실 · 정책 밖 유형(이 갈래의 고침 제안). 바로 반영하지 않는다."""
    return getattr(change, "item_type", None) not in ITEM_TYPES


def propose_added(session: Any, target: Any, card: dict[str, Any], added: str, *, known: str,
                  replies: dict[str, list[str]]) -> Optional[Proposal]:
    """대상(``target``)이 :func:`proposable` 이면 지금 글 끝에 ``added`` 를 붙인 고침 제안(모듈 설명), 아니면 ``None``(부르는 쪽
    예전 길). ``card`` 는 부르는 쪽 안 꾸러미(``common`` — 제안 까닭 · 제안한 이 · 근거 · 시각 · 숫자 허용 글, ``seen``)."""
    if not proposable(target):
        return None
    gates = text_gates([added], "")
    if FAIL in (gates["mask"], gates["hanja"]):
        return Proposal("mask", None)
    if not _numbers_ok([added], f"{known}\n{target.text or ''}", replies):  # 지금 그 항목 글의 숫자는 이미 지식이다
        return Proposal("numbers", None)
    joined = f"{(target.text or '').rstrip()} {added}"
    dup = _duplicate(joined, card["seen"])
    if dup is not None or _open_on(session, target.item_key):
        return Proposal(dup or "open_proposal", None)
    common = card["common"]
    reason = common["reason"].replace(_HEAD, f"{_HEAD}지금 지식에 더할 말 · 사람 승인 · ", 1)[:500]
    fields = {**common, "reason": reason, "known": f"{common['known']}\n{target.text or ''}"}
    return Proposal(None, lambda: propose_update(session, key=target.item_key, base_version=target.version,
                                                 after={"text": joined}, skip_gates=SKIP, **fields))
