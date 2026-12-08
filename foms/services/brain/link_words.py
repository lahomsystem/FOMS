"""연결 카드 맨 위 한 문장 — '무엇을 어디에 잇는지, 승인하면 무엇이 달라지는지'를 사장님 말로.

종류마다 틀 하나(``{a}`` = 시작 이름, ``{b}`` = 끝 이름). 이름은 「」 로 묶고 조사는 이름 끝 글자로 고른다.
틀에 없는 새 종류는 :data:`FALLBACK` 한 줄로 받는다.
"""
from __future__ import annotations

from typing import Optional

from foms.services.brain.constants import OP_LINK_REMOVE

#: 종류 → 문장 틀. ``{a}`` ``{b}`` 는 「이름」, 뒤에 붙는 ``(이/가)`` 꼴은 :func:`_josa` 가 받침을 보고 고른다.
LINK_SENTENCES: dict[str, str] = {
    "answers": "손님이 {b}(을/를) 물으면 AI가 {a} 문구를 참고해 답합니다.",
    "copy_in": "{a}의 내용이 {b}에도 똑같이 적혀 있다고 표시합니다. 한쪽이 바뀌면 다른 쪽도 확인하게 됩니다.",
    "value_from": "{a}의 값은 {b}에서 가져옵니다. 그쪽 값이 바뀌면 함께 바뀝니다.",
    "at_step": "{a}(은/는) {b} 단계에서 쓰는 지식이라고 정합니다.",
    "decided_by": "{a}(은/는) {b} 결정에서 나온 것이라고 기록합니다.",
    "about": "{a}(은/는) {b}에 대한 것이라고 정합니다.",
    "applies_to": "{a} 규칙을 {b}에 적용합니다. {b}(을/를) 다룰 때 AI와 직원이 이 규칙을 보게 됩니다.",
    "requires": "{a}에는 {b}(이/가) 꼭 함께 있어야 한다고 정합니다.",
    "excludes": "{a}에는 {b}(을/를) 함께 쓸 수 없다고 정합니다.",
    "supersedes": "새 결정 {a}(이/가) 앞 지식 {b}(을/를) 대신합니다. 승인하면 {b}(은/는) 더 이상 쓰이지 않습니다.",
    "evidence_of": "{a} 기록을 {b}의 근거로 붙입니다.",
    "caused_by": "{b}(을/를) {a}의 원인으로 적어 둡니다.",
    "fixed_by": "{a}(은/는) {b}(으로/로) 고친다고 적어 둡니다.",
    "uses": "{a} 글이 {b}(을/를) 가져다 쓴다고 정합니다.",
    "refines": "{a}(은/는) {b}(을/를) 더 자세히 풀어 쓴 글이라고 정합니다.",
    "broader": "{a}(은/는) {b}에 속하는 더 좁은 지식이라고 정합니다.",
    "part_of": "{a}(은/는) {b} 제품의 한 부분이라고 정합니다.",
    "quantity_from": "{a}의 수량은 {b} 표를 따라 정합니다.",
}
FALLBACK = "{a}(과/와) {b}(을/를) 서로 이어 둡니다."
#: 종류 → ⑥ 지식 연결 카드의 물음(같은 뜻을 '맞습니까?' 로 묻는다).
LINK_QUESTIONS: dict[str, str] = {
    "answers": "손님이 {b}(을/를) 물으면 {a} 문구를 참고해 답하는 게 맞습니까?",
    "copy_in": "{a}의 내용이 {b}에도 똑같이 적혀 있는 게 맞습니까?",
    "value_from": "{a}의 값을 {b}에서 가져오는 게 맞습니까?",
    "at_step": "{a}(은/는) {b} 단계에서 쓰는 지식이 맞습니까?",
    "decided_by": "{a}(은/는) {b} 결정에서 나온 것이 맞습니까?",
    "about": "{a}(은/는) {b}에 대한 것이 맞습니까?",
    "applies_to": "{a} 규칙을 {b}에 적용하는 게 맞습니까?",
    "requires": "{a}에는 {b}(이/가) 꼭 함께 있어야 합니까?",
    "excludes": "{a}에는 {b}(을/를) 함께 쓸 수 없는 게 맞습니까?",
    "supersedes": "새 결정 {a}(이/가) 앞 지식 {b}(을/를) 대신하는 게 맞습니까?",
    "evidence_of": "{a} 기록이 {b}의 근거가 맞습니까?",
    "caused_by": "{a}의 원인이 {b}(이/가) 맞습니까?",
    "fixed_by": "{a}(은/는) {b}(으로/로) 고치는 게 맞습니까?",
    "uses": "{a} 글이 {b}(을/를) 가져다 쓰는 게 맞습니까?",
    "refines": "{a}(은/는) {b}(을/를) 더 자세히 풀어 쓴 글이 맞습니까?",
    "broader": "{a}(은/는) {b}에 속하는 더 좁은 지식이 맞습니까?",
    "part_of": "{a}(은/는) {b} 제품의 한 부분이 맞습니까?",
    "quantity_from": "{a}의 수량을 {b} 표에 따라 정하는 게 맞습니까?",
}
FALLBACK_QUESTION = "{a}(과/와) {b}(을/를) 이어도 맞습니까?"
_BATCHIM_DIGITS = frozenset("013678")  # 영 · 일 · 삼 · 육 · 칠 · 팔 — 숫자 끝 이름의 받침


def _batchim(name: str) -> bool:
    """이름 끝 글자에 받침이 있나(괄호 · 따옴표는 건너뛰고, 모르는 글자는 없다고 본다)."""
    for ch in reversed(name.strip()):
        if "가" <= ch <= "힣":
            return (ord(ch) - ord("가")) % 28 != 0
        if ch.isdigit():
            return ch in _BATCHIM_DIGITS
        if ch.isalpha():
            return False
    return False


def _josa(label: str, pair: str) -> str:
    """``(을/를)`` 꼴 쌍 하나를 이름의 받침에 맞게 고른다. ``(으로/로)`` 는 ㄹ 받침이면 '로'."""
    with_b, without = pair.split("/")
    if with_b == "으로":
        last = label.strip().rstrip(")」'\" ")[-1:]
        ends_rieul = "가" <= last <= "힣" and (ord(last) - ord("가")) % 28 == 8
        return without if not _batchim(label) or ends_rieul else with_b
    return with_b if _batchim(label) else without


def _fill(template: str, a: str, b: str) -> str:
    """틀의 ``{a}`` ``{b}`` 를 「이름」 으로 채우고 바로 뒤 ``(을/를)`` 쌍을 풀어 쓴다."""
    out = template
    for key, name in (("a", a), ("b", b)):
        token = "{%s}" % key
        while token in out:
            at = out.index(token)
            rest = out[at + len(token):]
            tail = ""
            if rest.startswith("("):
                end = rest.index(")")
                tail = _josa(name, rest[1:end])
                rest = rest[end + 1:]
            out = out[:at] + f"「{name}」" + tail + rest
    return out


def link_question(kind: Optional[str], from_label: str, to_label: str) -> str:
    """⑥ 지식 연결 카드의 물음 한 줄(종류 뜻이 드러나게)."""
    return _fill(LINK_QUESTIONS.get(kind or "", FALLBACK_QUESTION), from_label or "이름 없음", to_label or "이름 없음")


def link_sentence(op: str, kind: Optional[str], from_label: str, to_label: str) -> str:
    """연결 카드 한 문장. 끊기 카드는 '지금 이어져 있는 뜻'을 먼저 풀어 준다."""
    body = _fill(LINK_SENTENCES.get(kind or "", FALLBACK), from_label or "이름 없음", to_label or "이름 없음")
    if op == OP_LINK_REMOVE:
        return f"이 연결을 끊습니다. 지금은 이렇게 이어져 있습니다. {body}"
    return body
