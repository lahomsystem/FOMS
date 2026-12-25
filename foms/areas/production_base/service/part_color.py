"""엣지와 재단 카드의 색 이름표를 만들고 같은 색 도면끼리 모은다."""

from __future__ import annotations

import math
from typing import Any, Callable, Optional

from foms.areas.production_base.service.part_card_state import FINISHED_STATES
from foms.areas.production_base.service.part_constants import (
    COLOR_LABEL_PARTS,
    EDGE_COMMON_COLORS,
)
from foms.areas.production_base.service.production_dashboard_display import (
    _production_material,
)
from foms.services.orders.drawing_confirm_partial import file_item_uids, item_ref
from foms.services.orders.item_no_drawing import drop_no_drawing

#: 색이 둘 이상이거나 색을 모르는 도면의 묶음 열쇠. 색 열쇠는 ``#`` 로 시작하지 않아 겹치지 않는다.
GROUP_TWO = "#two"
GROUP_NONE = "#none"
_COMMON_KEYS: tuple[str, ...] = tuple(color.lower() for color in EDGE_COMMON_COLORS)

#: 이름표 글자의 폭(em, 22px 글자 기준). Pretendard Variable 800 을 브라우저에서 잰 값보다 조금 넉넉하다.
#: 작게 어림하면 안 들어가는 이름이 큰 글자로 남아 두 줄이 된다.
_EM_HANGUL = 0.86
_EM_SPACE = 0.22
_EM_OTHER = 1.0  # 드물게 쓰는 그 밖의 글자

_EM_ASCII: tuple[tuple[str, float], ...] = (
    ("ijlI|!'.,:;\\·", 0.4),  # 잰 값 0.19 ~ 0.36
    ("frt()[]{}/\"-_^`", 0.48),  # 잰 값 0.37 ~ 0.47
    ("abcdeghknopqsuvxyz", 0.62),  # 잰 값 0.54 ~ 0.61
    ("BEFJKLPRSTZ0123456789", 0.67),  # 잰 값 0.54 ~ 0.67
    ("ACDGHNOQUVXY#$&*+<=>?~", 0.76),  # 잰 값 0.62 ~ 0.75
    ("mwMW%@", 1.02),  # 잰 값 0.82 ~ 1.02
)

#: 이 폭(em)까지는 글자를 줄이지 않는다. 자주 쓰는 네 색은 모두 이 안에 든다.
LABEL_EM_FROM = 5

#: 표시 값의 끝. 이보다 긴 이름도 가장 작은 글자를 쓴다.
LABEL_EM_CAP = 24


def linked_items(sd: dict[str, Any], entry: dict[str, Any]) -> tuple[list[dict[str, Any]], list[str]]:
    """도면에 이어진 품목들과 그 이름들(빈 이름은 뺀다). ``item_uids`` 로 찾고 없으면 마법사 시트로 찾는다."""
    items = sd.get("items") if isinstance(sd.get("items"), list) else []
    refs = {item_ref(items, i): it for i, it in enumerate(items) if isinstance(it, dict)}
    linked = [refs[uid] for uid in file_item_uids(sd, entry) if uid in refs]
    names = [str(it.get("product_name") or it.get("name") or "").strip() for it in linked]
    return linked, [name for name in names if name]


def color_key(text: Any) -> str:
    """색을 견줄 열쇠. 빈칸을 모두 빼고 영문은 소문자로 바꾼다."""
    return "".join(str(text or "").split()).lower()


def is_common(text: Any) -> bool:
    """자주 쓰는 네 색인지. 빈칸을 뺀 글이 똑같을 때만 True 이고, 아니면 이름표를 빨간 글로 쓴다."""
    return color_key(text) in _COMMON_KEYS


def _glyph_em(ch: str) -> float:
    """글자 한 자의 폭(em)."""
    if ch.isspace():
        return _EM_SPACE
    if "가" <= ch <= "힣":
        return _EM_HANGUL
    return next((em for chars, em in _EM_ASCII if ch in chars), _EM_OTHER)


def label_em(text: Any) -> float:
    """이름표 글의 폭을 조금 넉넉하게 어림한 값(22px 글자 기준 em)."""
    return round(sum(_glyph_em(ch) for ch in str(text or "")), 3)


def shrink_mark(text: Any) -> int:
    """카드 ``data-pp-cw`` 에 넣을 값. 짧은 이름은 0, 긴 이름은 올림한 em 이다(:data:`LABEL_EM_CAP` 까지)."""
    em = label_em(text)
    return 0 if em <= LABEL_EM_FROM else min(math.ceil(em), LABEL_EM_CAP)


def _group(colors: list[str]) -> str:
    """같은 색끼리 모을 묶음 열쇠. 색이 둘 이상이면 :data:`GROUP_TWO`, 없으면 :data:`GROUP_NONE`."""
    if not colors:
        return GROUP_NONE
    return GROUP_TWO if len(colors) > 1 else color_key(colors[0])


def card_color(sd: dict[str, Any], entry: dict[str, Any], first: str, part: str) -> Optional[dict[str, Any]]:
    """색 이름표 자료 ``{segs, text, group, run, n, cw}``. 엣지와 재단이 아니면 None.

    도면에 이어진 품목의 색을 모두 쓰고(같은 색은 한 번), 이어지지 않았으면 카드 색(``first``)을 쓴다. ``run`` 과 ``n`` 은
    :func:`color_runs` 가 채운다.
    """
    if part not in COLOR_LABEL_PARTS:
        return None
    linked, names = linked_items(sd, entry)
    if names:
        found = [_production_material(it) for it in linked]
    elif first:
        found = [first]
    else:  # 품목이 여럿인 주문의 이어지지 않은 도면은 품목 색을 모두 보인다
        items = sd.get("items") if isinstance(sd.get("items"), list) else []
        found = [_production_material(it) for it in drop_no_drawing(items) if isinstance(it, dict)]
    colors: list[str] = []
    for text in found:
        if text and color_key(text) not in {color_key(c) for c in colors}:
            colors.append(text)
    joined = " · ".join(colors)
    return {"segs": [{"text": text, "rare": not is_common(text)} for text in colors], "text": joined,
            "group": _group(colors), "run": "", "n": 0, "cw": shrink_mark(joined)}


def color_rank(card: dict[str, Any], part: str) -> tuple[Any, ...]:
    """색으로 세우는 차례 — 네 색 → 드문 색(가나다) → 색이 둘 이상 → 모르는 색. 엣지와 재단이 아니면 빈 tuple."""
    if part not in COLOR_LABEL_PARTS:  # 색 이름표를 쓰는 공정만 색끼리 모은다
        return ()
    group = (card.get("color") or {}).get("group") or GROUP_NONE
    if group in _COMMON_KEYS:
        return (0, _COMMON_KEYS.index(group), "")
    if group == GROUP_TWO:
        return (2, 0, "")
    if group == GROUP_NONE:
        return (3, 0, "")
    return (1, 0, group)


def color_runs(cards: list[dict[str, Any]], part: str, head: Callable[[dict[str, Any]], Any]) -> list[dict[str, Any]]:
    """정렬한 카드에 "같은 색 N장" 묶음을 단다. 상태와 색이 같고 나란히 선 카드가 한 묶음이다.

    묶음 번호(``run``)는 묶음의 모든 카드에, 수(``n``)는 아직 안 끝난 첫 카드에만 두 장 이상일 때 단다. ``head`` 는 상태를 뽑는 정렬
    열쇠다. 카드의 ``color`` 를 고쳐 같은 목록을 돌려준다.
    """
    if part not in COLOR_LABEL_PARTS:
        return cards
    runs: list[list[dict[str, Any]]] = []
    last: Any = None
    for card in cards:
        key = (head(card), (card.get("color") or {}).get("group") or GROUP_NONE)
        if not runs or key != last:
            runs.append([])
            last = key
        runs[-1].append(card)
    for no, run in enumerate(runs, 1):
        if not run[0].get("color") or run[0]["color"]["group"] in (GROUP_TWO, GROUP_NONE):
            continue
        left = [c for c in run if c["state"] not in FINISHED_STATES]
        for c in run:
            c["color"].update(run=str(no), n=0)
        if len(left) > 1:
            left[0]["color"]["n"] = len(left)
    return cards
