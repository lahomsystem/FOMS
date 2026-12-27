"""'내 공정' 탭. 파트 계정이 작업 중인 도면 카드와 오늘 끝낸 카드를 시공일 · 주문으로 묶는다.

DB 는 읽지 않는다. 표시 줄과 판 맥락은 부르는 쪽이 만들어 넘긴다.
"""

from __future__ import annotations

import datetime
from collections import Counter
from typing import Any, Iterable, Iterator, NamedTuple, Optional

from foms.areas.production_base.service import mark_crew as mc
from foms.areas.production_base.service import part_board as pb
from foms.areas.production_base.service.date_panes import key_slot
from foms.areas.production_base.service.home_day import production_home_day
from foms.areas.production_base.service.order_card import order_entry
from foms.areas.production_base.service.part_access import part_account_parts
from foms.areas.production_base.service.part_board_ctx import factory_files, for_part
from foms.areas.production_base.service.part_constants import (
    MARK_STATE_DONE,
    PRODUCTION_PART_LABELS,
    WORK_PART_KEYS,
)
from foms.areas.production_base.service.part_holders import kst_day
from foms.areas.production_base.service.production_home_read_model import NO_SHIP_LABEL
from foms.areas.production_base.service.restart_card import (
    RESTART_TEXT,
    old_held,
    stands,
)
from foms.areas.production_base.service.ship_dates import PANE_NONE, PANE_PAST, row_due
from foms.services.orders.drawing_fix import file_successor

#: 왼쪽 띠 맨 위 줄 열쇠 · 글.
STRIP_ALL = "all"
STRIP_ALL_LABEL = "전체"
STRIP_ALL_SUB = "모든 날"

#: 출고일이 없는 묶음 열쇠(날짜 탭 장 열쇠와 같은 값).
NO_DAY_KEY = PANE_NONE

#: 제작 완료(시공 대기) 줄의 ``home_view`` 값.
FINISHED_VIEW = "done"


class Sheet(NamedTuple):
    """탭에서 볼 도면 한 장."""

    row: dict[str, Any]
    gone: bool  # 제작 완료로 넘어간 주문인가
    entry: dict[str, Any]
    position: tuple[int, int, int]  # (줄 차례, 도면 번호, 그 주문의 도면 수)
    replaced: str  # 이 도면이 이어받은 옛 도면 열쇠(없으면 빈 글)


class _MyCards(NamedTuple):
    """모은 카드. ``heads`` 는 주문 번호마다 (묶음 열쇠, 제목)."""

    active: list[dict[str, Any]]
    done: list[tuple[datetime.datetime, dict[str, Any]]]
    heads: dict[int, tuple[str, str]]


def finished_rows(rows: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """제작 완료로 넘어간 첫 화면 줄(시공 대기). 오늘 끝낸 장만 '오늘 끝낸 것'에 남긴다."""
    return [row for row in rows if row.get("home_view") == FINISHED_VIEW]


def strip_key(row: dict[str, Any], today: datetime.date, drawing_key: Optional[str] = None) -> str:
    """카드가 서는 띠 줄 열쇠. 날짜 탭에서 그 주문이 선 첫 장이고, 날짜를 나눈 주문이면 그 도면이 보이는 가장 이른 장이다.

    띠에 없는 장(지난 출고일 · 출고일 없음)이면 빈 글.
    """
    key = key_slot(row, drawing_key, today)[0]
    return "" if key in (PANE_PAST, PANE_NONE) else key


def _done_at(mark: Any, user_id: Any) -> Optional[datetime.datetime]:
    """그 장 · 그 파트에서 내 몫을 완료한 때(UTC). 작업하는 사람 목록이 없는 옛 완료 줄은 줄의 완료 칸을 본다.

    내 몫이 아직이거나 내 것이 아니면 None.
    """
    people = mc.crew_of(mark)
    item = mc.find(people, user_id)
    if item is not None:
        return mc.from_iso(item.get("done_at")) if mc.is_done(item) else None
    if not people and str(mark.state or "") == MARK_STATE_DONE and user_id is not None and mark.done_by_user_id == user_id:
        return getattr(mark, "done_at", None) or getattr(mark, "updated_at", None)
    return None


def rows_by_ship_day(rows: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """출고일이 빠른 순(지난 날이 맨 위). 출고일이 없으면 맨 뒤, 같은 날은 주문 번호 순."""
    def key(row: dict[str, Any]) -> tuple[int, datetime.date, int]:
        day = row_due(row)
        return (0, day, int(row["id"])) if day else (1, datetime.date.min, int(row["id"]))
    return sorted(rows, key=key)


def sheets_in_order(rows: Iterable[dict[str, Any]], ctx: dict[str, Any], finished: Iterable[dict[str, Any]] = ()) -> Iterator[Sheet]:
    """보는 공장의 도면을 출고일 · 주문 · 도면 번호 순으로 하나씩 낸다. 제작 완료 줄(``finished``)은 그 뒤에 낸다."""
    lines = [*((row, False) for row in rows_by_ship_day(rows)), *((row, True) for row in rows_by_ship_day(finished))]
    for pos, (row, gone) in enumerate(lines):
        # 도면이 0장인 제작 완료 주문은 '도면 없음' 카드 한 장으로 본다
        files = ctx["files"].get(int(row["id"])) or ([order_entry()] if gone else [])
        successor = file_successor(row.get("structured_data"))
        for no, entry in factory_files(row, files, factory=ctx["factory"], scene=ctx["scene"]):
            yield Sheet(row, gone, entry, (pos, no, len(files)), successor.get(str(entry["key"]), ""))


def _tag(card: dict[str, Any], part: str, day_key: str) -> dict[str, Any]:
    card.update(part=part, part_label=PRODUCTION_PART_LABELS[part], day_key=day_key)
    return card


def _group_head(row: dict[str, Any], today: datetime.date) -> tuple[str, str]:
    """(묶음 열쇠, 제목) — 'YYYY-MM-DD' · "12/1 (화)"(날짜 탭 장 제목과 같다), 출고일 없음은 ('none', '출고일 없음')."""
    day = row_due(row)
    if day is None:
        return NO_DAY_KEY, NO_SHIP_LABEL
    return day.isoformat(), production_home_day(day, today)["label"]


def group_days(cards: list[dict[str, Any]], heads: dict[int, tuple[str, str]]) -> list[dict[str, Any]]:
    """정렬된 카드 → 날짜 묶음 ``[{key, title, day_key, count, orders: [{id, name, count, cards}]}]``. 이어진 같은 날 · 같은 주문을 묶는다."""
    days: list[dict[str, Any]] = []
    for card in cards:
        key, title = heads[int(card["order_id"])]
        if not days or days[-1]["key"] != key:
            days.append({"key": key, "title": title, "day_key": card["day_key"], "count": 0, "orders": []})
        orders = days[-1]["orders"]
        if not orders or orders[-1]["id"] != card["order_id"]:
            orders.append({"id": card["order_id"], "name": card["customer_name"], "count": 0, "cards": []})
        orders[-1]["cards"].append(card)
        orders[-1]["count"] += 1
        days[-1]["count"] += 1
    return days


def _my_share(sheet: Sheet, part: str, uid: Any, ctx: dict[str, Any], today: datetime.date) -> Optional[tuple[bool, Optional[datetime.datetime]]]:
    """이 장 · 이 파트가 내 카드면 (다시 시작할 카드인가, 내가 끝낸 때). 내 것이 아니고 오늘 끝낸 것도 아니면 None."""
    oid, key = int(sheet.row["id"]), str(sheet.entry["key"])
    mark = ctx["slots"].get((oid, key, part))
    # 도면이 바뀌면 새 도면에는 내 줄이 없다. 옛 도면에서 내 몫이 작업 중이었으면 다시 시작할 카드로 남긴다
    restart = not sheet.gone and stands(mark, uid, old_held(oid, sheet.entry, ctx["current_keys"].get(oid, ()), ctx["by_sheet"], part,
                                                            uid, sheet.replaced))
    if mark is None:
        return (True, None) if restart else None
    held = mc.share_of(mc.crew_of(mark), uid) == mc.SHARE_HELD and not sheet.gone  # 제작 완료 줄에는 작업 중인 것이 없다
    when = None if held else _done_at(mark, uid)
    if not held and not restart and (when is None or kst_day(when) != today):
        return None
    return restart, when


def _my_cards(user: Any, parts: list[str], sheets: Iterable[Sheet], ctx: dict[str, Any], today: datetime.date) -> _MyCards:
    """도면마다 내 카드를 만들어 안 끝낸 것과 끝낸 것으로 가른다."""
    part_ctx = {part: for_part(ctx, user, part) for part in parts}
    found = _MyCards([], [], {})
    for sheet in sheets:
        day_key = strip_key(sheet.row, today, str(sheet.entry["key"]))
        for part in parts:
            share = _my_share(sheet, part, getattr(user, "id", None), ctx, today)
            if share is None:
                continue  # 카드를 만들지 않아 계산을 아낀다
            restart, when = share
            card = _tag(pb.build_card(sheet.row, sheet.entry, sheet.position, ctx["slots"], part_ctx[part]), part, day_key)
            found.heads.setdefault(int(sheet.row["id"]), _group_head(sheet.row, today))
            if restart:
                card["restart"] = RESTART_TEXT
                found.active.append(card)
            elif card["mine_row"] and not sheet.gone:
                found.active.append(card)
            elif when is not None and card["done_by_me"] and card["state"] in ("done", "need"):
                found.done.append((when, card))
    found.done.sort(key=lambda item: (item[0], -int(item[1]["order_id"]), -int(item[1]["no"])), reverse=True)
    return found


def _strip_lines(strip: list[dict[str, Any]], active: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """날짜 탭 띠 앞에 '전체' 줄을 더하고, 줄마다 안 끝낸 카드 수를 센다."""
    counts = Counter(card["day_key"] for card in active)
    return [{"key": STRIP_ALL, "label": STRIP_ALL_LABEL, "sub": STRIP_ALL_SUB, "count": len(active)},
            *({"key": d["key"], "label": d["label"], "sub": d["sub"], "count": counts[d["key"]]} for d in strip)]


def build_my_steps(user: Any, rows: list[dict[str, Any]], ctx: dict[str, Any], strip: list[dict[str, Any]], *,
                   today: datetime.date, cap: Optional[int] = None,
                   finished: Iterable[dict[str, Any]] = ()) -> Optional[dict[str, Any]]:
    """'내 공정' 탭 재료.

    Args:
        user: 보는 사람(파트 계정이 아니면 None 을 돌려준다).
        rows: 카드를 만들 줄(``part_board_ctx.card_rows``).
        ctx: ``rows`` 와 ``finished`` 로 만든 판 맥락(``part_board_ctx.board_ctx``).
        strip: 날짜 탭 띠 줄(``production_home_days`` 의 ``strip``).
        today: KST 오늘. 띠 줄과 '오늘 끝낸 것'을 가른다.
        cap: 카드 상한(없으면 판과 같다).
        finished: 제작 완료로 넘어간 줄(:func:`finished_rows`). 오늘 내가 끝낸 장만 ``done`` 에 들고 띠 숫자에는 안 센다.

    Returns:
        ``{strip: [{key, label, sub, count}], days: [{key, title, day_key, count, orders: [{id, name, count, cards}]}],
        done: [카드], hidden, done_hidden}``. ``done`` 은 늦게 끝낸 것부터, ``hidden`` · ``done_hidden`` 은 상한에 밀린 장 수.
    """
    parts = [p for p in WORK_PART_KEYS if p in part_account_parts(user)]  # 엣지는 보기만 해서 내 카드가 없다
    if not parts:
        return None
    cap = pb.PART_BOARD_CARD_CAP if cap is None else cap
    active, done, heads = _my_cards(user, parts, sheets_in_order(rows, ctx, finished), ctx, today)
    shown = active[:cap]
    return {"strip": _strip_lines(strip, active), "days": group_days(shown, heads), "done": [card for _when, card in done[:cap]],
            "hidden": len(active) - len(shown), "done_hidden": max(0, len(done) - cap)}
