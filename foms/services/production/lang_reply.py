"""서버가 다 만든 한글 문장 → 그 언어(설계서 ``docs/specs/2026-12-03-production-english_SPEC.md`` §4-3 — 안내 글 · 막는 글 · 바뀐 것 뒤 글).

글 바꾸기 규칙은 하나다 — :func:`foms.services.production.lang.tr_text`(꼭 같은 열쇠 → 자리 꼴 → 문장마다 · ' · ' 조각마다, 사람 글 자리
``HUMAN_SLOTS`` 는 그대로). 화면 조각을 바꾸는 틀 거르개 ``tr_html`` · 스크립트 ``FomsProdLang.text`` 와 같은 표 · 같은 규칙이라 한 글은 어디서나
같은 영어가 된다. 이 모듈은 그 규칙을 서버 쪽 다 만든 문장에 쓰는 자리를 모은다:

* :func:`reply_text` · :func:`reply_body` — 생산 API 응답 몸의 ``error`` · ``message``(``foms/api/production/lang_reply`` 가 누른 계정 언어로 돌려준다).
* :func:`localize_block` — '남은 공정' [끝] 자리 막힘 칸 글 · 까닭.
* :func:`detail_words` — '바뀐 것' 뒤 글(메모 · 사유 본문은 손대지 않는다).
"""

from __future__ import annotations

import re
from typing import Any, Optional

from foms.services.production.lang import EN, t, tr_text
from foms.services.production.lang_en import WORDS

#: 품목 취소 줄 종류(``item_cancel_tag.ITEM_CANCEL_KIND`` 와 같은 값 — 그 모듈을 읽으면 서로 부르는 고리가 생겨 값만 둔다).
ITEM_CANCEL_KIND = "item_cancel"
#: 바뀐 것 뒤 글에서 사람이 적은 글이 시작되는 머리 — 그 뒤는 손대지 않는다(메모 · 반려 사유 본문).
HUMAN_HEADS = ("메모: ", "사유: ")
_NUMS = r"\d+(?: · \d+)*"
_DRAWING_NUMS = re.compile(rf"도면 ({_NUMS})(?: (바뀜|새로 추가|빠짐))?")
_FACTORY_NO = re.compile(r"도면 (\d+)/(\d+)")
#: 확정 뒤 품목 취소 사유 이름(``drawing_confirm_partial_view._REASON_LABELS`` 값) — 뒤 괄호 메모는 그대로.
CANCEL_REASONS = ("고객 변심", "기타")


def reply_text(text: Any, lang: str) -> Any:
    """다 만든 문장 하나를 그 언어로(:func:`~foms.services.production.lang.tr_text` 와 같은 규칙). 한글 · 빈 값 · 글이 아닌 값은 그대로.

    Args:
        text: 서버가 만든 한글 문장(``error`` · ``message`` · 막힘 까닭).
        lang: ``'ko'`` · ``'en'``.

    Returns:
        영어 문장, 또는 맞는 열쇠 · 꼴이 없으면 받은 글 그대로.
    """
    if lang != EN or not isinstance(text, str) or not text:
        return text
    return tr_text(text, EN)


def localize_block(block: Optional[dict[str, Any]], lang: str) -> Optional[dict[str, Any]]:
    """막힘 칸 ``{kind, text, why, code}`` → 그 언어의 사본(칸 글 · 까닭 글 문장째). 한글 · None 은 그대로(같은 객체)."""
    if lang != EN or not block:
        return block
    return {**block, 'text': reply_text(block.get('text'), EN), 'why': reply_text(block.get('why'), EN)}


def detail_words(text: str, kind: Any = None) -> str:
    """바뀐 것 뒤 글 → 영어 — 우리가 정한 조각만('도면 2 · 3 바뀜' → 'Drawing 2 · 3 changed' · '메모:' · '사유:' 머리 · 공장 바뀜
    '도면 2/2' · 품목 취소 사유 이름 · 취소 주문 안내). 메모 · 사유 본문 · 품목 이름 · 공장 이름(칩)은 적힌 그대로다(설계서 §2-2)."""
    if text in WORDS:
        return t(text, EN)
    cut = min((text.find(h) for h in HUMAN_HEADS if h in text), default=-1)
    head, human = (text, "") if cut < 0 else (text[:cut], text[cut:])
    if kind == ITEM_CANCEL_KIND:  # 품목 취소 사유 이름(괄호 메모 그대로)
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


def reply_body(body: Optional[dict[str, Any]], lang: str) -> bool:
    """API 응답 몸 ``{success, data, error}`` 의 ``error`` · ``message`` · ``data.message`` 를 그 언어로(제자리). 바꿨으면 True."""
    if lang != EN or not isinstance(body, dict):
        return False
    changed = False
    for holder in (body, body.get("data")):
        if not isinstance(holder, dict):
            continue
        for field in ("error", "message"):
            new = reply_text(holder.get(field), lang)
            if new is not holder.get(field) and new != holder.get(field):
                holder[field] = new
                changed = True
    return changed


__all__ = ["HUMAN_HEADS", "detail_words", "localize_block", "reply_body", "reply_text"]
