"""엣지 파트 도면 카드 색 이름표 — 색 이름 크게 · 드문 색 빨강 · 같은 색끼리 모으기(사장님 2026-12-02 답 220 ~ 227, 시안 2판).

* 이름표 = 카드 맨 위(도면 그림 위) 22px 굵은 글. 색 = 그 장에 이은 품목 색 모두(같은 색은 한 번 — 띄어쓰기만 다른 글도 한 번,
  처음 적힌 그대로, 답 222 "색이 둘이면 둘 다 적기"). 못 이은 장은 카드 색 칸 값 그대로(:func:`~.part_board.card_item_parts`), 그 값이 빈
  장(품목이 둘 이상인 주문의 못 이은 장)은 주문 품목 색 모두(사장님 2026-12-18 — 같으면 하나, 다르면 둘 다). 그래도 비면 "색은 도면에서 확인해 주세요"(작은 회색 글 — 안내 글이라 빨강 아님).
* 빨강(답 220 · 224): 띄어쓰기를 모두 뺀 글이 네 색(:data:`~.part_constants.EDGE_COMMON_COLORS`) 가운데 하나와 똑같을 때만 지금
  글자색, 그 밖은 빨강. 색이 둘이면 드문 쪽만 빨강, 한 칸에 손으로 여러 색을 적은 글("바탕 포그그레이 홈바 티크 우드")은 쪼개지 않고
  한 글로 본다(넷과 똑같지 않으니 빨강). 영문은 대소문자를 보지 않는다. 그 밖의 비슷한 글 맞추기(오타 · '화이트색')는 하지 않는다.
* 판 차례(답 223 · 225 · 226): 지금 상태 차례(:func:`~.part_card_state.sort_rank` — 미정 → 작업 중 → 완료 → 막힘) 안에서 네 색(화이트 →
  클린 화이트 → 포그 그레이 → 샌드 그레이) → 드문 색 가나다 → 색이 둘인 장 → 색을 모르는 장, 그 안은 지금처럼 주문 · 장 번호 순.
* "같은 색 N장"(답 227): 나란히 선 같은 묶음(같은 상태 자리 · 같은 색)에서 엣지를 안 끝낸 장 수 — 묶음의 첫 안 끝낸 카드에만, 한 장이면
  글 없음. 색이 둘인 장 · 모르는 장 묶음은 세지 않는다. 카드는 화면에서 자리를 옮기지 않으므로 화면(foms-production-parts-fresh.js)이
  묶음 번호(``run`` — 카드 ``data-pp-run``)로 같은 규칙을 다시 센다.
* 엣지만(답 221): 다른 파트 카드는 ``color`` 가 None — 그 화면은 바이트 그대로. 쿼리 0(이미 든 주문 JSON).
* 이름표 · 빨간 글은 날짜 판 · '내 공정' · '작업 중' 탭 · 남의 공장 카드 모두(답 227 · 234). 같은 색끼리 모으는 차례와 "같은 색 N장"은
  날짜 판만(:func:`color_runs` 를 거친 카드) — 다른 곳 카드는 ``run`` 이 빈 글이라 묶음 글이 안 선다.
* 긴 이름은 글자를 조금 작게(답 250 — 한 줄에 안 들어가는 이름만 22px 대신 18px, 그래도 안 들어가면 두 줄): 서버는 글 폭만 어림하고
  (:func:`label_em` → ``cw`` — 짧은 이름은 0 이라 이름표 바이트 그대로), 22px 로 들어가는지는 화면(parts.css)이 이름표 실제 폭 · 글자 크기 ·
  "같은 색 N장" 유무로 견준다(JS 없음 — 처음 그릴 때부터 맞는 크기, 화면 JS 가 N장 글을 켜고 꺼도 CSS 가 따라간다).
"""

from __future__ import annotations

import math
from typing import Any, Callable, Optional

from foms.services.orders.drawing_confirm_partial import file_item_uids, item_ref
from foms.services.orders.item_no_drawing import drop_no_drawing
from foms.services.production.part_card_state import FINISHED_STATES
from foms.services.production.part_constants import COLOR_LABEL_PARTS, EDGE_COMMON_COLORS
from foms.services.production_dashboard_display import _production_material

#: 색이 둘 이상인 장 · 색을 모르는 장의 묶음 열쇠(색 열쇠는 띄어쓰기를 뺀 글이라 ``#`` 로 시작하지 않는다).
GROUP_TWO = "#two"
GROUP_NONE = "#none"
_COMMON_KEYS: tuple[str, ...] = tuple(color.lower() for color in EDGE_COMMON_COLORS)

#: 이름표 글자 폭(em, 22px 글자 기준 · 글자 사이 -0.01em 포함) — Pretendard Variable 800 실측(2026-12-02 Playwright)보다 조금 넉넉히
#: (작게 어림하면 안 들어가는 이름이 22px 로 남아 두 줄). 한글 음절 11,172자는 모두 0.854. 생산 화면 숫자는 고정 폭(tabular-nums 0.658).
_EM_HANGUL = 0.86
_EM_SPACE = 0.22
_EM_OTHER = 1.0  # 한자 · 그 밖 기호(실측 0.93 ~ 0.99, 드묾)
_EM_ASCII: tuple[tuple[str, float], ...] = (
    ("ijlI|!'.,:;\\·", 0.4),  # 0.19 ~ 0.36(가운뎃점 · 0.28)
    ("frt()[]{}/\"-_^`", 0.48),  # 0.37 ~ 0.47
    ("abcdeghknopqsuvxyz", 0.62),  # 0.54 ~ 0.61
    ("BEFJKLPRSTZ0123456789", 0.67),  # 0.54 ~ 0.67
    ("ACDGHNOQUVXY#$&*+<=>?~", 0.76),  # 0.62 ~ 0.75
    ("mwMW%@", 1.02),  # 0.82 ~ 1.02
)
#: 이 폭(em) 이하는 표시 없음 — 네 색(가장 긴 '클린 화이트' 4.49em)과 짧은 이름은 이름표 바이트 그대로.
LABEL_EM_FROM = 5
#: 표시 값 끝 — 이보다 긴 이름은 이 값(태블릿 판 카드 폭 251 ~ 342px 에서는 어느 쪽이든 18px).
LABEL_EM_CAP = 24


def linked_items(sd: dict[str, Any], entry: dict[str, Any]) -> tuple[list[dict[str, Any]], list[str]]:
    """``item_uids``(없으면 마법사 시트)로 이은 품목들과 그 이름들(빈 이름 뺌) — 못 이으면 이름이 빈 목록.

    Args:
        sd: 주문 structured_data.
        entry: 확정 도면 항목.

    Returns:
        ``(이은 품목들, 이름들)``.
    """
    items = sd.get("items") if isinstance(sd.get("items"), list) else []
    refs = {item_ref(items, i): it for i, it in enumerate(items) if isinstance(it, dict)}
    linked = [refs[uid] for uid in file_item_uids(sd, entry) if uid in refs]
    names = [str(it.get("product_name") or it.get("name") or "").strip() for it in linked]
    return linked, [name for name in names if name]


def color_key(text: Any) -> str:
    """견줄 색 열쇠 — 띄어쓰기(모든 빈칸 글자)를 빼고 영문은 작은 글자로.

    Args:
        text: 적힌 색 글.

    Returns:
        열쇠 글(빈 글이면 빈 글).
    """
    return "".join(str(text or "").split()).lower()


def is_common(text: Any) -> bool:
    """자주 쓰는 네 색인지 — 띄어쓰기를 뺀 글이 넷 가운데 하나와 똑같을 때만(답 220 · 224).

    Args:
        text: 적힌 색 글.

    Returns:
        넷 가운데 하나면 True(지금 글자색), 아니면 False(빨간 글).
    """
    return color_key(text) in _COMMON_KEYS


def _glyph_em(ch: str) -> float:
    """글자 한 자 폭(em) — 한글 · 빈칸 · 영문 숫자 기호 무리(:data:`_EM_ASCII`) · 그 밖."""
    if ch.isspace():
        return _EM_SPACE
    if "가" <= ch <= "힣":
        return _EM_HANGUL
    return next((em for chars, em in _EM_ASCII if ch in chars), _EM_OTHER)


def label_em(text: Any) -> float:
    """이름표 글 폭 어림(22px 글자 기준 em) — 잰 값보다 조금 넉넉하게(답 250).

    Args:
        text: 이름표 글(색이 둘이면 " · "로 이은 글).

    Returns:
        em(소수 셋째 자리). 빈 글이면 0.
    """
    return round(sum(_glyph_em(ch) for ch in str(text or "")), 3)


def shrink_mark(text: Any) -> int:
    """이름표 표시 값(카드 ``data-pp-cw``) — 짧은 이름(:data:`LABEL_EM_FROM` em 이하)은 0(표시 없음), 그 밖은 올린 em(:data:`LABEL_EM_CAP` 까지).

    Args:
        text: 이름표 글.

    Returns:
        0 또는 ``LABEL_EM_FROM + 1`` ~ ``LABEL_EM_CAP``.
    """
    em = label_em(text)
    return 0 if em <= LABEL_EM_FROM else min(math.ceil(em), LABEL_EM_CAP)


def _group(colors: list[str]) -> str:
    """판에서 모을 묶음 열쇠 — 색 하나 = 그 색 열쇠, 둘 이상 = :data:`GROUP_TWO`, 없음 = :data:`GROUP_NONE`."""
    if not colors:
        return GROUP_NONE
    return GROUP_TWO if len(colors) > 1 else color_key(colors[0])


def card_color(sd: dict[str, Any], entry: dict[str, Any], first: str, part: str) -> Optional[dict[str, Any]]:
    """엣지 카드 이름표 자료 — 이은 품목 색 모두(같은 색 한 번), 못 이은 장은 카드 색 칸 값(``first``).

    Args:
        sd: 주문 structured_data.
        entry: 확정 도면 항목.
        first: 카드 색 칸 값(:func:`~.part_board.card_item_parts` 의 색 — 못 이은 장 · '도면 없음' 주문 카드가 쓴다).
        part: 카드 파트.

    Returns:
        엣지 · 재단(:data:`~.part_constants.COLOR_LABEL_PARTS`)이면 ``{segs: [{text, rare}], text, group, run, n, cw}`` — ``text`` = 색들을 " · "로 이은 글(품목 줄 · 확인 창 · 크게 보기가 베낀다),
        ``run`` · ``n`` = "같은 색 N장" 묶음 번호 · 장 수(:func:`color_runs` 가 채운다, 처음엔 빈 글 · 0), ``cw`` = 긴 이름 표시
        (:func:`shrink_mark` — 짧으면 0). 다른 파트는 None.
    """
    if part not in COLOR_LABEL_PARTS:
        return None
    linked, names = linked_items(sd, entry)
    if names:
        found = [_production_material(it) for it in linked]
    elif first:
        found = [first]
    else:  # 품목이 둘 이상인 주문의 못 이은 장 — 품목 색 모두(같으면 하나, 다르면 둘 다; 사장님 2026-12-18 "품목 색을 모두 띄우기")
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
    """판 차례 열쇠(상태 차례 다음) — 엣지 · 재단은 네 색(정한 차례) → 드문 색(가나다) → 색 둘 → 모르는 장. 다른 파트는 빈 열쇠(지금 차례 그대로).

    Args:
        card: 카드 dict(``color`` — :func:`card_color`).
        part: 판 파트.

    Returns:
        견줄 tuple — 다른 파트는 ``()``.
    """
    if part not in COLOR_LABEL_PARTS:  # 재단도 같은 색끼리(사장님 2026-12-10)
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
    """정렬한 엣지 · 재단 카드에 "같은 색 N장" 묶음을 단다 — 나란히 선 같은 (상태 자리 · 색) 카드가 한 묶음.

    묶음 번호(``run``)는 색 묶음(색 둘 · 모르는 장 빼고)의 모든 카드에, 장 수(``n`` — 그 파트를 안 끝낸 장)는 그 묶음 첫 안 끝낸 카드에만,
    두 장 이상일 때만 단다. 다른 파트는 그대로 돌려준다.

    Args:
        cards: :func:`~.part_board.sort_cards` 가 정렬한 카드들.
        part: 판 파트.
        head: 상태 자리 열쇠(정렬 열쇠의 색 앞 몫 — 내 작업 먼저 · 상태 차례).

    Returns:
        같은 목록(카드 ``color`` 의 ``run`` · ``n`` 을 고친다).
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


__all__ = ["GROUP_NONE", "GROUP_TWO", "LABEL_EM_CAP", "LABEL_EM_FROM", "card_color", "color_key", "color_rank", "color_runs", "is_common",
           "label_em", "linked_items", "shrink_mark"]
