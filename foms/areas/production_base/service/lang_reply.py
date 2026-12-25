"""서버의 거절 · 안내 글과 '바뀐 것' 뒤 글을 영어로 바꾼다."""

from __future__ import annotations

import re
from typing import Any, Optional

from foms.areas.production_base.service.lang import EN, t, tr_text
from foms.areas.production_base.service.lang_en import WORDS

#: 품목 취소 줄 종류. ``item_cancel_tag.ITEM_CANCEL_KIND`` 와 같아야 한다. 그 모듈을 읽으면 import 가 돌고 돌아 값만 둔다.
ITEM_CANCEL_KIND = "item_cancel"

#: 이 머리글 뒤는 사람이 적은 글이라 번역하지 않는다.
HUMAN_HEADS = ("메모: ", "사유: ")
_NUMS = r"\d+(?: · \d+)*"
_DRAWING_NUMS = re.compile(rf"도면 ({_NUMS})(?: (바뀜|새로 추가|빠짐))?")
_FACTORY_NO = re.compile(r"도면 (\d+)/(\d+)")

#: 확정 뒤 품목 취소 사유 이름(``drawing_confirm_partial_view._REASON_LABELS`` 의 값). 뒤 괄호 메모는 번역하지 않는다.
CANCEL_REASONS = ("고객 변심", "기타")


def reply_text(text: Any, lang: str) -> Any:
    """서버가 만든 한글 문장 하나를 그 언어로. 한글 화면이거나 표에 없거나 글이 아니면 받은 값 그대로다."""
    if lang != EN or not isinstance(text, str) or not text:
        return text
    return tr_text(text, EN)


def localize_block(block: Optional[dict[str, Any]], lang: str) -> Optional[dict[str, Any]]:
    """막힌 까닭 ``{kind, text, why, code}`` 를 그 언어로 바꾼 사본. 한글이나 None 이면 받은 그대로."""
    if lang != EN or not block:
        return block
    return {**block, 'text': reply_text(block.get('text'), EN), 'why': reply_text(block.get('why'), EN)}


def detail_words(text: str, kind: Any = None) -> str:
    """'바뀐 것' 뒤 글에서 우리가 정한 조각만 영어로('도면 2 · 3 바뀜' → 'Drawing 2 · 3 changed').

    메모 · 사유 본문 · 품목 이름 · 공장 이름은 적힌 그대로 둔다.
    """
    if text in WORDS:
        return t(text, EN)
    cut = min((text.find(h) for h in HUMAN_HEADS if h in text), default=-1)
    head, human = (text, "") if cut < 0 else (text[:cut], text[cut:])
    if kind == ITEM_CANCEL_KIND:  # 사유 이름만 바꾸고 괄호 메모는 그대로
        head = " · ".join(_cancel_reason(part) for part in head.split(" · "))
    else:
        head = _FACTORY_NO.sub(lambda m: t("도면 {no}/{n}", EN, no=m.group(1), n=m.group(2)), head)
        head = _DRAWING_NUMS.sub(lambda m: t("도면 {nums}" + (f" {m.group(2)}" if m.group(2) else ""), EN, nums=m.group(1)), head)
    if human:
        label, _sep, rest = human.partition(" ")
        human = f"{t(label, EN)} {rest}"
    return head + human


def _cancel_reason(part: str) -> str:
    for label in CANCEL_REASONS:
        if part == label or part.startswith(label + "("):
            return t(label, EN) + part[len(label):]
    return part
