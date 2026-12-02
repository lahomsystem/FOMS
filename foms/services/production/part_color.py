"""엣지 파트 도면 카드 색 이름표 — 색 이름 크게 · 드문 색 빨강 · 같은 색끼리 모으기(사장님 2026-12-02 답 220 ~ 227, 시안 2판).

* 이름표 = 카드 맨 위(도면 그림 위) 22px 굵은 글. 색 = 그 장에 이은 품목 색 모두(같은 색은 한 번 — 띄어쓰기만 다른 글도 한 번,
  처음 적힌 그대로, 답 222 "색이 둘이면 둘 다 적기"). 못 이은 장은 카드 색 칸 값 그대로(:func:`~.part_board.card_item_parts` — 품목이
  둘 이상인 주문의 못 이은 장은 빈 값). 비면 "색은 도면에서 확인해 주세요"(작은 회색 글 — 안내 글이라 빨강 아님).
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
"""

from __future__ import annotations

from typing import Any, Callable, Optional

from foms.services.orders.drawing_confirm_partial import file_item_uids, item_ref
from foms.services.production.part_card_state import FINISHED_STATES
from foms.services.production.part_constants import EDGE_COMMON_COLORS, PART_EDGE
from foms.services.production_dashboard_display import _production_material

#: 색이 둘 이상인 장 · 색을 모르는 장의 묶음 열쇠(색 열쇠는 띄어쓰기를 뺀 글이라 ``#`` 로 시작하지 않는다).
GROUP_TWO = "#two"
GROUP_NONE = "#none"
_COMMON_KEYS: tuple[str, ...] = tuple(color.lower() for color in EDGE_COMMON_COLORS)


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
        엣지면 ``{segs: [{text, rare}], text, group, run, n}`` — ``text`` = 색들을 " · "로 이은 글(품목 줄 · 확인 창 · 크게 보기가 베낀다),
        ``run`` · ``n`` = "같은 색 N장" 묶음 번호 · 장 수(:func:`color_runs` 가 채운다, 처음엔 빈 글 · 0). 다른 파트는 None.
    """
    if part != PART_EDGE:
        return None
    linked, names = linked_items(sd, entry)
    found = [_production_material(it) for it in linked] if names else [first]
    colors: list[str] = []
    for text in found:
        if text and color_key(text) not in {color_key(c) for c in colors}:
            colors.append(text)
    return {"segs": [{"text": text, "rare": not is_common(text)} for text in colors], "text": " · ".join(colors),
            "group": _group(colors), "run": "", "n": 0}


def color_rank(card: dict[str, Any], part: str) -> tuple[Any, ...]:
    """판 차례 열쇠(상태 차례 다음) — 엣지만 네 색(정한 차례) → 드문 색(가나다) → 색 둘 → 모르는 장. 다른 파트는 빈 열쇠(지금 차례 그대로).

    Args:
        card: 카드 dict(``color`` — :func:`card_color`).
        part: 판 파트.

    Returns:
        견줄 tuple — 다른 파트는 ``()``.
    """
    if part != PART_EDGE:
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
    """정렬한 엣지 카드에 "같은 색 N장" 묶음을 단다 — 나란히 선 같은 (상태 자리 · 색) 카드가 한 묶음.

    묶음 번호(``run``)는 색 묶음(색 둘 · 모르는 장 빼고)의 모든 카드에, 장 수(``n`` — 엣지를 안 끝낸 장)는 그 묶음 첫 안 끝낸 카드에만,
    두 장 이상일 때만 단다. 다른 파트는 그대로 돌려준다.

    Args:
        cards: :func:`~.part_board.sort_cards` 가 정렬한 카드들.
        part: 판 파트.
        head: 상태 자리 열쇠(정렬 열쇠의 색 앞 몫 — 내 작업 먼저 · 상태 차례).

    Returns:
        같은 목록(카드 ``color`` 의 ``run`` · ``n`` 을 고친다).
    """
    if part != PART_EDGE:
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


__all__ = ["GROUP_NONE", "GROUP_TWO", "card_color", "color_key", "color_rank", "color_runs", "is_common", "linked_items"]
