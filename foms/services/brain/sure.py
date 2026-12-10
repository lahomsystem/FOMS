"""카드 가르기 — 이 카드를 '혼자 넣어도 되나 · 묶어서 한 번에 묻나 · 한 장씩 보나'(설계 글
``docs/specs/2026-12-08-brain-inbox-ask-redesign_SPEC.md`` 일 3 '가르기').

순수 함수 하나(:func:`lane_of`)다 — DB 를 읽지 않는다. 재료(``bits``)는 카드 재료(:mod:`.card_evidence` 의 ``proof`` · ``choices``)와
두 끝 지식의 종류 · 상표 · 앞서 거절된 적이 있는지(:mod:`.lane_facts` 가 질의 몇 번으로 센다)를 한 dict 로 모은 것이다.

차례(앞에서 걸리면 거기서 끝):

1. 연결 더하기가 아니거나 다시 보기 카드이거나, ⑥ 규칙 잇기 · ④ 같은 값 표시가 아니면 한 장씩(``single``) — 이름표 ① · 글 ② ·
   사장님 결정 ③ · 계산기 ⑤ · 연결 끊기가 여기에 든다.
2. 종류가 금액 · 수량 · 필요 · 제외 · 대체 · 값 · 수량 표 이면 한 장씩.
3. 시작이나 끝이 가격 규칙 · 사장님 결정 · 틀(template) · 정책이면 한 장씩.
4. 고를 곳(``choices``)이 있거나, 고를 곳을 세야 하는 카드인데 못 센 경우(사장님이 아닌 사람이 봄)면 한 장씩.
5. 근거 한 줄이 '없음'(``proof.from == "none"`` 이거나 화면에서 지웠어도 ``no_name`` 표지가 있으면)이면 저절로는 가지 않는다. 두 지식 글 앞부분
   (``glance`` 의 ``from`` · ``to``)이 둘 다 있으면 묶음(``group``, 사장님이 두 글을 나란히 보고 판단 — 2026-12-10 "걸러 낸 뒤 묶기"),
   한쪽이라도 비면 한 장씩. 근거 줄이 아예 없으면(나란히 보기가 대신하는 카드) 여기서 걸리지 않는다.
6. 적용 · 쓰기 · 자세히 풂 연결이고, 두 끝 상표가 같거나(한쪽이 공통이어도) 근거가 사례나 지식 글이고, 고를 곳이 없고, 같은 짝이
   거절된 적이 없으면 저절로(``auto``) — **여기서는 값만 정한다. 실제로 저절로 넣는 일은 이 모듈 몫이 아니다(:mod:`.auto_lane`).**
   다만 한 주 다시 확인에서 '아니요'가 많아 끈 종류(``auto_off``)는 저절로가 아니라 묶음이다(D362).
7. 나머지(다른 지식 글에서 옮긴 연결 · 공정 단계 · 같은 값 표시 …)는 묶음(``group``).
"""

from __future__ import annotations

from typing import Any, Mapping

from foms.services.brain.card_evidence import pickable
from foms.services.brain.constants import BRAND_COMMON, OP_LINK_ADD, RECHECK_ACTION
from foms.services.brain.inbox_bins import BIN_MARK, BIN_RULES, card_bin, change_ends
from foms.services.brain.reject_notes import is_unsure

__all__ = ["AUTO", "AUTO_KINDS", "GROUP", "SINGLE", "SINGLE_KINDS", "SINGLE_TYPES", "lane_of"]

AUTO, GROUP, SINGLE = "auto", "group", "single"
#: 한 장씩 보는 연결 종류 — 금액 · 수량 · 같이 있어야 함 · 같이 못 씀 · 대신함 · 값을 가져옴 · 수량 표.
SINGLE_KINDS: frozenset[str] = frozenset({"amount", "quantity", "requires", "excludes", "supersedes", "value_from",
                                          "quantity_from"})
#: 시작이나 끝이 이 종류의 지식이면 한 장씩 본다(가격 규칙 · 사장님 결정 · 틀). 정책은 12-08 사장님 결정으로 뺐다 — 정책 연결도 저절로 · 묶음으로
#: 간다(정책 내용 고치기는 여전히 사장님만 — constants.OWNER_ONLY_TYPES 는 그대로, 저절로 넣는 길은 연결 더하기만 받는다).
SINGLE_TYPES: frozenset[str] = frozenset({"price_rule", "owner_decision", "template"})
#: 저절로 넣을 수 있는 연결 종류.
AUTO_KINDS: frozenset[str] = frozenset({"applies_to", "uses", "refines"})
_PROOF_OK = ("case", "item")


def _same_brand(start: Any, end: Any) -> bool:
    """두 끝 상표가 같거나 한쪽이 공통인가(모르는 쪽이 있으면 아니다)."""
    if not start or not end:
        return False
    return start == end or BRAND_COMMON in (start, end)


def lane_of(change: Any, bits: Mapping[str, Any]) -> str:
    """카드 하나의 길 — ``"auto"`` · ``"group"`` · ``"single"``.

    ``change`` 는 제안 줄(``op`` · ``action`` · ``link_kind`` · ``item_type`` · ``fields`` · ``proposed_by`` …), ``bits`` 는 재료 dict —
    ``proof``(``{"from": "case" | "item" | "none", …}``) · ``choices``(센 고를 곳 목록, 못 셌으면 칸 없음) · ``start_type`` ·
    ``end_type`` · ``start_brand`` · ``end_brand`` · ``glance``(두 글 앞부분 ``{"from", "to"}``) · ``rejected_before``(같은 짝이 앞서 거절됨) · ``recheck`` ·
    ``auto_off``(저절로 넣기를 끈 연결 종류 — :mod:`.auto_switch`, 이 종류는 ``auto`` 대신 ``group``).
    """
    ends = change_ends(change)
    bin_ = card_bin(change.op, change.item_type, change.fields, change.link_kind, **ends)
    if change.op != OP_LINK_ADD or change.action == RECHECK_ACTION or bin_ not in (BIN_RULES, BIN_MARK):
        return SINGLE
    if is_unsure(getattr(change, "gates", None)):  # [모르겠음] 누른 카드는 사람이 다시 볼 때까지 저절로 넣지도 묶지도 않는다(D363)
        return SINGLE
    kind = change.link_kind
    if kind in SINGLE_KINDS or bits.get("recheck"):
        return SINGLE
    if SINGLE_TYPES & {bits.get("start_type"), bits.get("end_type")}:
        return SINGLE
    choices = bits.get("choices")
    if choices or (choices is None and pickable(change)):
        return SINGLE
    proof = bits.get("proof") or {}
    if proof.get("from") == "none" or bits.get("no_name"):  # no_name = 화면에서 지운 '근거 없음' 표지(card_evidence)
        glance = bits.get("glance") or {}  # 이름 없음 = 걸러 낸 것 — 두 글 앞부분이 둘 다 있으면 묶어서 나란히 보여 준다(저절로는 안 감)
        return GROUP if glance.get("from") and glance.get("to") else SINGLE
    if (kind in AUTO_KINDS and kind not in (bits.get("auto_off") or ())
            and _same_brand(bits.get("start_brand"), bits.get("end_brand"))
            and proof.get("from") in _PROOF_OK and not bits.get("rejected_before")):
        return AUTO
    return GROUP
