"""서버가 다 만든 한글 문장 → 영어(설계서 ``docs/specs/2026-12-03-production-english_SPEC.md`` §4-3 — 안내 글 · 막는 글).

막는 글(공정 · 보류 · 불량 · 제작 API 의 ``error`` · ``message``, 문지기 ``Gate.message``)은 여러 모듈이 한글로 다 만들어 돌려준다 —
자리를 채운 뒤(``f"도면 {left}장이 미완료예요…"``)라 열쇠로 바로 찾을 수 없는 글도 있다. 이 모듈은 다 만든 문장을 **문장째** 영어로 바꾼다.

* 표에 문장 그대로 있으면 그 영어(:func:`~foms.services.production.lang.t`).
* 없으면 안내 글 표(``lang_en/reply.py`` 의 ``WORDS`` — 자리 ``{이름}`` 이 든 열쇠만)의 꼴과 맞춰 본다: 자리는 아무 글이나 받고, 받은 값이
  숫자면 수로(수 갈림 ``n``), 표에 있는 낱말이면(공정 이름 '재단' · '도면 없음') 영어로, 그 밖(손님 · 직원 이름 · '2공장')은 그대로 넣는다.
* 맞는 꼴이 없으면 받은 글 그대로(한글) — 옮기지 않은 글이 화면에서 비지 않는다.

꼴 맞추기를 ``reply.py`` 열쇠로만 하는 까닭: 날짜 화면의 ``'{rel} {word}'`` 같은 짧은 꼴은 아무 문장에나 맞는다. 한글은 들여다보지 않는다(쿼리 0).
"""

from __future__ import annotations

import re
from functools import lru_cache
from typing import Any, Optional

from foms.services.production.lang import EN, SLOT_RE, t
from foms.services.production.lang_en import PARTS, WORDS

#: 꼴을 맞춰 볼 표 파일(``lang_en/<이름>.py``).
REPLY_PART = "reply"
#: 품목 취소 줄 종류(``item_cancel_tag.ITEM_CANCEL_KIND`` 와 같은 값 — 그 모듈을 읽으면 서로 부르는 고리가 생겨 값만 둔다).
ITEM_CANCEL_KIND = "item_cancel"
#: 바뀐 것 뒤 글에서 사람이 적은 글이 시작되는 머리 — 그 뒤는 손대지 않는다(메모 · 반려 사유 본문).
HUMAN_HEADS = ("메모: ", "사유: ")
_NUMS = r"\d+(?: · \d+)*"
_DRAWING_NUMS = re.compile(rf"도면 ({_NUMS})(?: (바뀜|새로 추가|빠짐))?")
_FACTORY_NO = re.compile(r"도면 (\d+)/(\d+)")
#: 확정 뒤 품목 취소 사유 이름(``drawing_confirm_partial_view._REASON_LABELS`` 값) — 뒤 괄호 메모는 그대로.
CANCEL_REASONS = ("고객 변심", "기타")


@lru_cache(maxsize=1)
def _patterns() -> tuple[tuple[re.Pattern[str], str], ...]:
    """안내 글 표의 자리 든 열쇠 → 정규식(긴 열쇠 먼저 — 더 꼭 맞는 꼴이 이긴다)."""
    module = PARTS.get(REPLY_PART)
    keys = [key for key in getattr(module, "WORDS", {}) if SLOT_RE.search(key)]
    out = []
    for key in sorted(keys, key=len, reverse=True):
        body, last, seen = "", 0, set()
        for m in SLOT_RE.finditer(key):  # 같은 자리가 두 번이면 앞 값과 같아야 한다
            name = m.group(1)
            body += re.escape(key[last:m.start()]) + (f"(?P={name})" if name in seen else f"(?P<{name}>.+?)")
            seen.add(name)
            last = m.end()
        out.append((re.compile(body + re.escape(key[last:]), re.S), key))
    return tuple(out)


def _slot(value: str) -> Any:
    """꼴에서 뽑은 값 — 숫자는 수, 표 낱말은 영어, ' · ' 로 이은 목록('재단 3장 · 엣지 2장')은 조각마다 같은 규칙(조각은 꼴도 맞춰 본다),
    그 밖(이름 · 공장 이름)은 그대로."""
    text = value.strip()
    if text.isdigit():
        return int(text)
    if " · " in text:
        return " · ".join(str(reply_text(part, EN)) for part in text.split(" · "))
    return t(text, EN) if text in WORDS else value


def reply_text(text: Any, lang: str) -> Any:
    """다 만든 문장 하나를 그 언어로. 한글 · 빈 값 · 글이 아닌 값은 그대로.

    Args:
        text: 서버가 만든 한글 문장(``error`` · ``message`` · 막힘 까닭).
        lang: ``'ko'`` · ``'en'``.

    Returns:
        영어 문장, 또는 맞는 열쇠 · 꼴이 없으면 받은 글 그대로.
    """
    if lang != EN or not isinstance(text, str) or not text:
        return text
    if text in WORDS:
        return t(text, EN)
    for pattern, key in _patterns():
        m = pattern.fullmatch(text)
        if m:
            return t(key, EN, **{name: _slot(value) for name, value in m.groupdict().items()})
    return text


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


__all__ = ["HUMAN_HEADS", "REPLY_PART", "detail_words", "localize_block", "reply_body", "reply_text"]
