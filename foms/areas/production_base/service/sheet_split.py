"""분할시공 주문의 작업 시트. 처음 열 차수를 고르고, 배지 · 차수 줄 · 날짜 단추 · 공정 줄에 적을 값을 만든다. 조회하지 않는다."""

from __future__ import annotations

import datetime
from typing import Any, Iterable, Optional

from foms.areas.production_base.service.changed_after_made import changed_after_made
from foms.areas.production_base.service.date_groups import DateGroup, date_done_map
from foms.areas.production_base.service.part_constants import WORK_PART_KEYS
from foms.areas.production_base.service.part_progress import part_progress
from foms.areas.production_base.service.sheet_step_lines import TONE_OK, idle_line, step_line
from foms.services.split_install.rounds import Round, split_rounds
from foms.services.split_install.view import DONE_WORD, split_install
from foms.core.clock import md_hm
from foms.services.drawing_confirm_cleanup import resolve_final_drawing_files
from foms.services.orders.drawing_confirm_partial import file_item_uids

#: 모든 차수의 도면을 함께 보는 주소 값(``?day=all``).
ALL_DAYS = "all"
NOT_YET_WORD = "시공 전"
MADE_WORD, MAKING_WORD = "제작 완료", "제작 중"


def _is_over(one: Round) -> bool:
    """그 차수의 시공이 끝났는지. 도면 없이 나가는 제품은 공장이 만들지 않고, 외주 제품은 끝 표시가 남지 않아 보지 않는다."""
    made = [product for product in one.products if product.has_drawing]
    return all(product.is_done for product in [product for product in made if not product.is_outside] or made)


def opening_day(order: Any, groups: list[DateGroup], day: Optional[str]) -> Optional[str]:
    """시트가 보일 날. 주소에 날이 없으면 시공이 안 끝난 첫 차수(모두 끝났으면 마지막 차수)의 날이다."""
    rounds = {one.day: one for one in split_rounds(order)} if groups and not day else {}
    if not rounds:
        return day
    left = [group.day for group in groups if group.day in rounds and not _is_over(rounds[group.day])]
    return left[0] if left else groups[-1].day


def _head_round(rounds: tuple[Round, ...], picked: Optional[DateGroup]) -> Round:
    """머리와 차수 줄이 말할 차수. 시공이 끝난 차수의 도면을 보는 동안에도 지금 만들 차수를 적는다."""
    left = [one for one in rounds if not _is_over(one)]
    shown = next((one for one in rounds if picked and one.day == picked.day), None)
    if shown and (shown in left or not left):
        return shown
    return left[0] if left else rounds[-1]


def _is_made(sd: dict[str, Any], marks: list[Any], groups: list[DateGroup], day: str, stage: str, changed: Iterable[str]) -> bool:
    """그 차수 도면의 제작이 모두 끝났는지. 도면을 차수로 나눌 수 없는 주문은 주문 전체로 본다."""
    group = next((one for one in groups if one.day == day), None)
    keys = group.need_keys if group else None
    if group and not keys:
        return False
    if group and date_done_map(sd, groups=groups).get(day):
        return True
    if stage == "제작완료" and not set(changed) & set(keys or changed):
        return True
    return all(part_progress(sd, marks, part, keys=keys)["done"] for part in WORK_PART_KEYS)


def _name_line(names: list[str]) -> str:
    return f"{names[0]} 외 {len(names) - 1}" if len(names) > 1 else "".join(names)


def _step_lines(sd: dict[str, Any], marks: list[Any], shown: list[DateGroup], over: set[str]) -> dict[str, dict[str, Any]]:
    """보이는 차수의 공정 줄. 시공이 끝난 차수는 '시공 끝' 이고, 섞여 있으면 남은 차수만 세고 앞에 제품 이름을 적는다."""
    left = [group for group in shown if group.day not in over]
    keys = {key for group in left for key in group.need_keys}
    lines = {}
    for part in WORK_PART_KEYS:
        if not left:
            lines[part] = {**idle_line(part), "rest": DONE_WORD, "tone": TONE_OK, "done": True}
            continue
        line = step_line(sd, marks, part, keys=keys) if keys else idle_line(part)
        if len(left) < len(shown):
            line = {**line, "hand": False, "names": _name_line([name for group in left for name in group.names]),
                    "rest": "완료" if line["done"] else line["rest"]}
        lines[part] = line
    return lines


def _changed_notes(sd: dict[str, Any], shown: list[DateGroup], changed: dict[str, datetime.datetime]) -> list[dict[str, str]]:
    """제작 완료 뒤에 도면이 바뀐 제품. 바뀐 날마다 하나로 묶는다."""
    names = {ref: name for group in shown for ref, name in zip(group.uids, group.names, strict=True)}
    by_day: dict[str, list[str]] = {}
    for entry in resolve_final_drawing_files(sd):
        if entry["key"] in changed:
            mine = [names[ref] for ref in file_item_uids(sd, entry) if ref in names]
            by_day.setdefault(md_hm(changed[entry["key"]]).split(" ")[0], []).extend(mine)
    return [{"names": " · ".join(dict.fromkeys(mine)), "md": md} for md, mine in by_day.items() if mine]


def _tab_words(tabs: list[dict[str, Any]], rounds: tuple[Round, ...], over: set[str]) -> None:
    by_day = {one.day: one for one in rounds}
    for tab in tabs:
        one = by_day.get(tab["day"])
        if one:
            tab.update(round=one, word=DONE_WORD if one.day in over else NOT_YET_WORD)


def attach_split(sheet: dict[str, Any], order: Any, sd: dict[str, Any], marks: list[Any], groups: list[DateGroup]) -> None:
    """분할시공 주문이면 시트에 차수 값을 싣는다. 아닌 주문과 AS 주문에는 ``split`` 이 없다.

    Args:
        sheet: 전체 화면 시트의 값. 고른 날의 도면만 남긴 뒤에 부르고, 제자리에서 고친다.
        order: 주문.
        sd: 주문 ``structured_data``.
        marks: 이 주문의 작업 표시.
        groups: 이 주문의 날짜 묶음. 도면이 제품과 이어지지 않았으면 빈 목록이고, 그때는 배지와 차수 줄만 싣는다.
    """
    rounds = () if sheet.get("is_as") else split_rounds(order)
    if not rounds:
        return
    picked = sheet["day_pick"]
    over = {one.day for one in rounds if _is_over(one)}
    head = _head_round(rounds, picked)
    changed = changed_after_made(sd, marks, groups) if groups else {}
    word = MADE_WORD if _is_made(sd, marks, groups, head.day, sheet["stage"], changed) else MAKING_WORD
    sheet["split"] = split_install(order, head.day, word, is_office=False, by_first_day=True)
    sheet["head_day"] = head.day
    if not groups:
        return
    shown = [picked] if picked else groups
    _tab_words(sheet["day_tabs"], rounds, over)
    sheet["changed_notes"] = _changed_notes(sd, shown, changed)
    has_over = any(group.day in over for group in shown)
    if picked or has_over:
        sheet["step_lines"] = _step_lines(sd, marks, shown, over)
        sheet["steps_done"] = sum(1 for line in sheet["step_lines"].values() if line["done"])
        sheet["steps_uncounted"] = has_over
