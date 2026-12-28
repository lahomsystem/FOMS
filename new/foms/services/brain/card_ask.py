"""카드마다 '질문 하나 · 예 / 아니요 / 모르겠음'(설계 글 ``docs/specs/2026-12-08-brain-inbox-ask-redesign_SPEC.md`` '서버가 카드마다 내려
줄 ask' — 화면 일꾼과 맞춘 약속, 칸 이름 · 꼴을 바꾸지 않는다).

``card.ask = {"question", "yes", "no", "unsure", "chain", "edit"}``

- **물음**은 칸(:func:`.inbox_bins.card_bin`)마다 한 줄 합니다체. ① 이름표 · ② 넣기 / 고치기 / 그만 쓰기(금액이 있으면 값을 넣어
  "45,000원이 맞습니까?") · ④ 같은 내용이 적혀 있나 · ⑥ 연결 카드 물음(:func:`.link_words.link_question`) · ⑥ 다시 보기. 금액을 카드
  재료에서 못 찾으면 금액 없는 물음으로 묻는다. ③ 사장님 결정은 물음 없이 ``unsure`` 만 참(그 카드 단추는 그대로).
- **예 · 아니요**는 화면이 부를 길을 알려 준다 — ``act`` = ``apply`` · ``reject`` · ``pick``(``/pick`` 의 ``pick`` 값은 ``this`` · ``keep`` ·
  ``drop``). 아니요의 ``reasons`` 는 칸마다 두세 문장 — 고른 문장이 거절 까닭 한 줄(코드 ``other``, 새 거절 코드 없음)이 된다.
- **고를 곳**(``chain``)은 :mod:`.card_evidence` 가 센 ``choices`` 를 차례 물음으로 바꾼 것 — 앞 물음이 '아니요'면 다음 끝을 묻고,
  '예'면 ``/pick other``(그 키)로 보낸다.
- ``edit`` 은 '내용이 틀려요' 갈래 — 고칠 곳(``where`` 글 · 항목)과 그 항목 화면 주소.
"""

from __future__ import annotations

import re
from typing import Any, Optional
from urllib.parse import quote

from foms.services.brain.constants import (
    LINK_OPS, OP_CREATE, OP_DELETE, OP_LINK_ADD, OP_LINK_REMOVE, OP_RETIRE, OP_UPDATE, RECHECK_ACTION,
)
from foms.services.brain.inbox_bins import (
    BIN_CALC, BIN_CONTENT, BIN_DECIDE, BIN_MARK, BIN_NAMES, BIN_RULES, card_bin, change_ends,
)
from foms.services.brain.link_words import _fill, link_question

__all__ = ["REASONS", "ask_of", "push_unsure_last"]

#: 아니요 까닭 문장(칸마다 둘 ~ 셋, 합니다체 · 80자 안 · 한 줄 — 거절 까닭 한 줄 관문을 지난다).
REASONS: dict[str, tuple[str, ...]] = {
    BIN_NAMES: ("이름이 맞지 않습니다", "이미 다른 이름으로 쓰고 있습니다", "이름표가 겹쳐 헷갈립니다"),
    BIN_CONTENT: ("내용이 사실과 다릅니다", "지금은 필요하지 않습니다", "글을 다시 써야 합니다"),
    BIN_MARK: ("두 곳의 내용이 서로 다릅니다", "한쪽만 따로 관리합니다", "둘은 관계없습니다"),
    BIN_CALC: ("계산기 값과 다릅니다", "지금은 쓰지 않는 항목입니다"),
    BIN_RULES: ("둘은 관계없습니다", "관계는 있지만 종류가 다릅니다", "지금은 이렇게 쓰지 않습니다"),
    "recheck": ("지금은 이어 둘 필요가 없습니다", "처음부터 잘못 이은 것입니다", "바뀐 내용과 맞지 않습니다"),
}
#: 금액을 넣어 물을 실음 칸(``coupon_value`` 처럼 원이 아닐 수 있는 칸 · 표(``prices`` · ``values``)는 뺀다).
_MONEY_KEYS = ("price", "amount", "price_30cm", "price_1cm", "price_1m")
#: 항목 화면이 없는 바깥 자리 머리(:func:`.inbox_bins.ref_label` 이 읽는 이름표와 같은 갈래).
_OUTSIDE = ("form:", "macro:", "store:", "screen:", "calc:")
_NUMBER = re.compile(r"-?\d+(?:\.\d+)?")


def _money(value: Any) -> Optional[str]:
    """실음 칸 값 → '45,000원'(숫자가 아니면 ``None``)."""
    if isinstance(value, bool):
        return None
    if isinstance(value, str) and _NUMBER.fullmatch(value.strip().replace(",", "")):
        value = float(value.strip().replace(",", ""))
    if not isinstance(value, (int, float)):
        return None
    number = int(value) if float(value).is_integer() else value
    return f"{number:,}원"


def _amount(change: Any) -> Optional[str]:
    """제안이 새로 정하는 금액 한 줄 — 새 지식 · 고침의 실음 칸 ``after`` 에서(없으면 ``None`` — 금액 없는 물음)."""
    if change.op not in (OP_CREATE, OP_UPDATE):
        return None
    entry = (change.fields or {}).get("payload")
    after = entry.get("after") if isinstance(entry, dict) else None
    before = entry.get("before") if isinstance(entry, dict) else None
    if not isinstance(after, dict):
        return None
    for key in _MONEY_KEYS:
        if key in after and (not isinstance(before, dict) or before.get(key) != after[key]):
            return _money(after[key])
    return None


def _labels(change: Any, name: str) -> Optional[str]:
    """① 이름표 물음 — 새 대표 이름이 있으면 '앞으로 …라고 부를까요?', 다른 이름만 늘면 '…라고도 부를까요?'."""
    entry = (change.fields or {}).get("payload")
    after = entry.get("after") if isinstance(entry, dict) and isinstance(entry.get("after"), dict) else {}
    before = entry.get("before") if isinstance(entry, dict) and isinstance(entry.get("before"), dict) else {}
    new = after.get("pref_label")
    old = before.get("pref_label") or name
    if isinstance(new, str) and new.strip() and new != before.get("pref_label"):
        return _fill("{a}(을/를) 앞으로 {b}(이/)라고 부를까요?", str(old), new.strip())
    added = [a for a in (after.get("aliases") or []) if isinstance(a, str) and a.strip() and a not in (before.get("aliases") or [])]
    if added:
        return _fill("{a}(을/를) {b}(이/)라고도 부를까요?", str(old), added[0].strip())
    return None


def _question(bin_: str, change: Any, view: dict[str, Any], name: str, recheck: bool) -> str:
    """칸 · 동작별 물음 한 줄(모듈 설명)."""
    link = view.get("link") or {}
    start, end = link.get("from_label") or "이름 없음", link.get("to_label") or "이름 없음"
    if recheck:
        return _fill("{a}(과/와) {b}(을/를) 연결한 것이 지금도 맞습니까?", start, end)
    if bin_ == BIN_MARK:
        return _fill("{a}의 내용이 {b}에도 똑같이 적혀 있습니까?", start, end)
    if change.op == OP_LINK_ADD:
        return link.get("question") or link_question(change.link_kind, start, end)
    if change.op == OP_LINK_REMOVE:
        return _fill("{a}(과/와) {b}의 연결을 끊을까요?", start, end)
    if bin_ == BIN_NAMES:
        found = _labels(change, name)
        if found:
            return found
    amount = _amount(change)
    if amount:
        return f"{amount}이 맞습니까?"
    if change.op == OP_CREATE:
        return "이 내용을 회사 지식에 넣을까요?"
    if change.rollback_of_version is not None:
        return "이전 내용으로 되돌릴까요?"
    if change.op == OP_UPDATE:
        return "이렇게 고칠까요?"
    if change.op == OP_RETIRE:
        return "이제 쓰지 않을까요?"
    if change.op == OP_DELETE:
        return "이 지식을 지울까요?"
    return "이대로 처리할까요?"


def _edit(change: Any, bin_: str) -> Optional[dict[str, str]]:
    """'내용이 틀려요' 갈래 — 고칠 곳(글 · 항목)과 항목 화면 주소(바깥 자리 · 키 없음은 ``None``)."""
    key = change.link_from if change.op in LINK_OPS else change.item_key
    if not key or key.startswith(_OUTSIDE) or bin_ == BIN_DECIDE:
        return None
    where = "text" if change.op in (OP_CREATE, OP_UPDATE) and bin_ == BIN_CONTENT and "text" in (change.fields or {}) else "item"
    return {"where": where, "href": f"/brain/items/{quote(key, safe='/:')}"}


def ask_of(change: Any, view: dict[str, Any], name: str) -> dict[str, Any]:
    """카드의 머리 제안 하나 → ``ask``(모듈 설명). ``view`` 는 :func:`.inbox.change_view` 가 만든 그 제안의 재료.

    ③ 사장님 결정 카드는 ``unsure`` 만 참이고 나머지 칸은 비운다(그 카드 단추는 그대로)."""
    bin_ = card_bin(change.op, change.item_type, change.fields, change.link_kind, **change_ends(change))
    if bin_ == BIN_DECIDE:
        return {"question": None, "yes": None, "no": None, "unsure": True, "chain": [], "edit": None}
    recheck = change.action == RECHECK_ACTION
    choices = view.get("choices") or []
    picking = recheck or bin_ == BIN_RULES or bool(choices)
    yes = {"act": "pick", "pick": "keep" if recheck else "this", "label": "예"} if picking else {
        "act": "apply", "pick": None, "label": "예"}
    no = {"act": "pick", "pick": "drop", "reasons": list(REASONS["recheck"])} if recheck else {
        "act": "reject", "pick": None, "reasons": list(REASONS.get(bin_, REASONS[BIN_CONTENT]))}
    chain = [{"key": c["key"], "label": c["label"], "question": _fill("그러면 {b}(과/와)는 맞습니까?", "", c["label"])}
             for c in choices]
    return {"question": _question(bin_, change, view, name, recheck), "yes": yes, "no": no, "unsure": True, "chain": chain,
            "edit": _edit(change, bin_)}


def push_unsure_last(cards: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """카드 목록 → [모르겠음]으로 미룬 카드(``card["unsure"]`` 참)를 맨 뒤로(나머지 차례는 그대로 · 미룬 카드끼리도 본디 차례)."""
    return [c for c in cards if not c.get("unsure")] + [c for c in cards if c.get("unsure")]
