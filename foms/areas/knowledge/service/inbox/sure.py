"""카드 가르기 — 이 카드를 '혼자 넣어도 되나 · 묶어서 한 번에 묻나 · 한 장씩 보나'."""

from __future__ import annotations

from typing import Any, Mapping

from foms.areas.knowledge.service.inbox.card_evidence import pickable
from foms.areas.knowledge.service.inbox.inbox_bins import BIN_MARK, BIN_RULES, card_bin, change_ends
from foms.areas.knowledge.service.inbox.reject_notes import is_unsure
from foms.areas.knowledge.service.items.constants import BRAND_COMMON, OP_LINK_ADD, RECHECK_ACTION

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
