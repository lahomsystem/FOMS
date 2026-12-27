"""글 안의 공장 이름을 색 있는 칩으로 바꾸는 Jinja 거르개."""

from __future__ import annotations

import re
from typing import Any

from markupsafe import Markup, escape

from foms.areas.production_base.service.factory_constants import (
    FACTORIES,
    FACTORY_LABELS,
)

_NUMBER_OF = {FACTORY_LABELS[f]: f for f in FACTORIES}
_LABEL_RE = re.compile("(" + "|".join(re.escape(FACTORY_LABELS[f]) for f in FACTORIES) + ")")
_CHIP = Markup('<em class="foms-fac foms-fac--{n}">{label}</em>')


def factory_chips(text: Any) -> Any:
    """글 안의 공장 이름을 칩으로 바꾼다. 나머지 글은 이스케이프한다."""
    if text is None or text == "":
        return text
    parts = _LABEL_RE.split(str(text))
    out = [_CHIP.format(n=_NUMBER_OF[part], label=part) if i % 2 else escape(part) for i, part in enumerate(parts)]
    return Markup("").join(out)


_SEG = " · "


def factory_line_chips(text: Any) -> Any:
    """상차 줄("상차 1공장 2장(제작 중) · 2공장 1장")을 공장마다 한 덩이로 묶어, 줄이 공장 사이에서만 바뀌게 한다.

    둘째 덩이 앞의 " · " 는 ``foms-fac-sep`` 로 감싼다. 줄이 바뀌어 맨 앞에 오면 CSS(``foms-load-split.css``)가 가린다.
    """
    if text is None or text == "":
        return text
    segs = []
    for i, part in enumerate(str(text).split(_SEG)):
        hit = _LABEL_RE.search(part)
        head, core = (part[:hit.start()], part[hit.start():]) if hit else (part, "")
        body, tail = core, ""
        if core.endswith(")") and "(" in core:
            body, tail = core[:core.rfind("(")], core[core.rfind("("):]
        inner = Markup('<span class="foms-fac-sep">{}</span>').format(_SEG) if i else Markup("")
        inner += escape(head)
        if body:
            inner += Markup('<span class="foms-fac-nw">{}</span>').format(factory_chips(body))
        if tail:
            inner += Markup('<wbr><span class="foms-fac-nw">{}</span>').format(tail)
        segs.append(Markup('<span class="foms-fac-seg">{}</span>').format(inner))
    return Markup('<span class="foms-fac-line"><span class="foms-fac-line__in">{}</span></span>').format(Markup("").join(segs))


def factory_item_chips(counts: Any) -> Any:
    """제품 이름 앞에 붙일 공장 칩. ``counts`` 는 그 제품의 ``{공장: 도면 수}`` 이고, 비었으면 빈 글이다.

    한 공장뿐이면 칩 하나("2공장"), 두 공장이면 도면 수를 붙인 칩 둘("1공장 1장" "2공장 2장")과 띄어쓰기 한 칸을 준다.
    """
    if not isinstance(counts, dict):
        return ""
    present = [f for f in FACTORIES if counts.get(f)]
    if not present:
        return ""
    if len(present) == 1:
        chips = [_CHIP.format(n=present[0], label=FACTORY_LABELS[present[0]])]
    else:
        chips = [_CHIP.format(n=f, label=f"{FACTORY_LABELS[f]} {counts[f]}장") for f in present]
    return Markup("").join(chips) + Markup(" ")


def factory_order_chips(counts_list: Any) -> Any:
    """접힌 주문 한 줄에 붙일 공장 칩 — 그 주문 제품들의 공장을 순서대로 한 번씩, 뒤에 띄어쓰기 한 칸. 비었으면 빈 글."""
    if not isinstance(counts_list, (list, tuple)):
        return ""
    present = [f for f in FACTORIES if any(isinstance(c, dict) and c.get(f) for c in counts_list)]
    if not present:
        return ""
    return Markup("").join(_CHIP.format(n=f, label=FACTORY_LABELS[f]) for f in present) + Markup(" ")
