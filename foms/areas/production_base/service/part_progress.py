"""도면 표시와 공정 칸을 함께 보고 공정별 진행과 제작 완료 · 검수 준비 여부를 판정한다."""

from __future__ import annotations

from typing import Any, Iterable, Optional

import foms.services.orders.drawing_factory as _drawing_factory
from foms.areas.production_base.service import mark_crew as _mark_crew
from foms.areas.production_base.service.factory_constants import DEFAULT_FACTORY
from foms.areas.production_base.service.part_constants import (
    BASIC_ALLOWED_PARTS,
    MARK_STATE_BASIC,
    MARK_STATE_DONE,
    MARK_STATE_NEED,
    MARK_STATE_NONE,
    ORDER_CARD_KEY,
    PART_ASSEMBLE,
    PART_CUT,
    PRODUCTION_PART_KEYS,
    PRODUCTION_PART_LABELS,
)
from foms.areas.production_base.service.steps import (
    PRODUCTION_WORK_STEP_DEFS,
    REWORK_KEYS,
    STEPS_INCOMPLETE_CODE,
    production_complete_block_body,
    production_steps_missing,
    rework_pick,
    step_done_map,
)
from foms.services.drawing_confirm_cleanup import resolve_final_drawing_files
from foms.services.feature_flags import pointer_hint

#: 검수를 맡기 전에 그 도면에서 끝나야 하는 공정. 엣지는 보기만 하는 공정이라 넣지 않는다.
INSPECT_PREREQ_PARTS: tuple[str, ...] = (PART_CUT, PART_ASSEMBLE)

#: 카드를 쓴 주문의 제작 완료를 막는 글의 앞부분. 뒤에 "재단 1장 · 검수 3장"이 붙는다.
CARDS_LEFT_MESSAGE = "미완료가 있어요"

#: 카드를 쓴 주문인데 지금 확정 도면이 없을 때. 수정 제작할 도면을 골라 둔 주문에서 도면이 모두 빠졌을 때만 나온다
#: (그 밖의 도면 없는 주문은 카드를 안 쓴 주문으로 본다, :func:`parts_in_use`).
NO_DRAWINGS_MESSAGE = "도면이 없어요 — 공정 칸을 완료로 처리하거나 관리자에게 말해 주세요."

#: 공정 칸을 손으로 켤 수 있는 확정 도면 수의 상한. 0 이면 도면이 한 장이라도 있을 때 도면 화면에서만 완료한다.
WHOLE_STEP_MAX_SHEETS = 0

#: 도면이 있는 주문의 공정 칸을 켜려 할 때의 거절 글(태블릿 · 폰 · 모르는 기기). 고르기는 :func:`step_per_sheet_message` 가 한다.
STEP_PER_SHEET_MESSAGE = "도면이 있는 주문은 [도면으로 보기]에서 완료해 주세요."

#: 같은 거절의 PC 글. PC 에는 [도면으로 보기] 단추가 없고 공정 칸을 누르면 도면 목록 창이 열린다.
STEP_PER_SHEET_MESSAGE_PC = "도면이 있는 주문은 도면 목록 창에서 완료해 주세요."


def mark_finished(part: str, state: Optional[str]) -> bool:
    """도면 하나가 그 공정에서 완료인지. 재단은 기본(BASIC)도 완료로 친다. ``state`` 가 None 이면 줄이 없는 것이다."""
    if part in BASIC_ALLOWED_PARTS:
        return state in (MARK_STATE_DONE, MARK_STATE_BASIC)
    return state == MARK_STATE_DONE


def cards_used(marks: Iterable[Any]) -> set[str]:
    """카드를 쓴 공정들. 미정이 아닌 표시 줄이 하나라도 있으면 쓴 것이다(교체된 옛 도면 줄도 센다)."""
    return {str(getattr(m, "part", "")) for m in marks
            if getattr(m, "part", None) in PRODUCTION_PART_KEYS
            and str(getattr(m, "state", None) or MARK_STATE_NONE) != MARK_STATE_NONE}


def order_card_parts(marks: Iterable[Any]) -> set[str]:
    """'도면 없음' 카드(``@order``)를 쓴 공정들."""
    return cards_used(m for m in marks if getattr(m, "drawing_key", None) == ORDER_CARD_KEY)


def parts_in_use(sd: Any, marks: Iterable[Any]) -> set[str]:
    """이 주문에서 공정 칸 대신 카드로 판단하는 공정들. 진행 · 제작 완료 · 검수 순서 · 손 체크 · 공정 칸 맞추기가 모두 이것을 읽는다.

    다시 만들 도면을 골라 수정 제작 중이면 표시가 모두 미정이어도 네 공정 모두 카드로 본다. 고른 도면이 끝나야 제작 완료가 되게 하려는
    것이다.

    확정 도면이 없으면 ``@order`` 줄만 센다. 도면이 빠지기 전의 옛 줄까지 세면 손으로 켠 칸이 안 보여 '도면 없음' 카드를 담을 수 있고,
    담는 순간 칸 맞추기가 켜 둔 칸을 끈다.
    """
    if rework_pick(sd, REWORK_KEYS):
        return set(PRODUCTION_PART_KEYS)
    marks = list(marks)
    if not resolve_final_drawing_files(sd if isinstance(sd, dict) else {}):  # 도면이 없고 @order 도 안 쓴 공정은 공정 칸이 기준이다
        return order_card_parts(marks)
    return cards_used(marks)


def current_keys(sd: Any, *, factory: Optional[int] = None) -> list[str]:
    """지금 확정 도면의 key 를 화면 순서로 준다. ``factory``(1 · 2)를 주면 그 공장 도면만."""
    sd = sd if isinstance(sd, dict) else {}
    if factory is None:
        return [entry["key"] for entry in resolve_final_drawing_files(sd)]
    return [entry["key"] for entry, f in _drawing_factory.current_factories(sd) if f == factory]


def order_card_mode(sd: Any, marks: Iterable[Any]) -> bool:
    """'도면 없음' 카드로 보는 주문인지. 확정 도면이 없고 ``@order`` 줄이 있으면 상태와 상관없이 그렇다."""
    sd = sd if isinstance(sd, dict) else {}
    return not resolve_final_drawing_files(sd) and any(getattr(m, "drawing_key", None) == ORDER_CARD_KEY for m in marks)


def sheet_keys(sd: Any, marks: Iterable[Any], *, factory: Optional[int] = None) -> list[str]:
    """진행을 셀 때 쓰는 도면 key. 확정 도면이 없고 ``@order`` 줄이 있으면 ``['@order']`` 다.

    ``@order`` 는 1공장 도면으로 치므로 2공장을 고르면 빈 목록이다.
    """
    marks = list(marks)
    if not order_card_mode(sd, marks):
        return current_keys(sd, factory=factory)
    return [ORDER_CARD_KEY] if factory in (None, DEFAULT_FACTORY) else []


def per_sheet_only(sd: Any) -> bool:
    """공정 칸을 손으로 켤 수 없는 주문인지(확정 도면이 :data:`WHOLE_STEP_MAX_SHEETS` 보다 많다). 끄기와 ``part_steps_sync`` 는 상관없다."""
    return len(current_keys(sd)) > WHOLE_STEP_MAX_SHEETS


def marks_by_part(marks: Iterable[Any]) -> dict[str, dict[str, Any]]:
    """표시 줄을 공정 → (도면 key → 줄)로 묶는다. 모르는 공정은 버린다."""
    out: dict[str, dict[str, Any]] = {}
    for mark in marks:
        part = getattr(mark, "part", None)
        if part in PRODUCTION_PART_KEYS:
            out.setdefault(str(part), {})[str(getattr(mark, "drawing_key", "") or "")] = mark
    return out


def _stored_step(sd: Any, part: str) -> dict[str, Any]:
    production = sd.get("production") if isinstance(sd, dict) else None
    steps = production.get("steps") if isinstance(production, dict) else None
    for step in steps if isinstance(steps, list) else []:
        if isinstance(step, dict) and step.get("key") == part:
            return step
    return {}


def _scoped(all_keys: list[str], keys: Optional[Iterable[str]]) -> list[str]:
    """``keys`` 를 주면 도면 목록을 그 안으로 줄인다. 순서는 그대로다."""
    if keys is None:
        return all_keys
    wanted = {str(k) for k in keys}
    return [k for k in all_keys if k in wanted]


def part_progress(sd: Any, marks: Iterable[Any], part: str, *, factory: Optional[int] = None,
                  keys: Optional[Iterable[str]] = None) -> dict[str, Any]:
    """한 공정의 진행. 날짜 줄 "재단 3/5" · 작업 시트 · 막힘 글이 모두 이 값을 쓴다.

    ``factory`` 를 주면 그 공장 도면만, ``keys`` 를 주면 그 날짜 묶음의 도면만 센다. 주문에 도면이 있는데 그 묶음에 하나도 없으면 남은
    것이 없으므로 완료다(공정 칸을 보지 않는다).

    Returns:
        ``{uses_cards, done, done_n, total_n, left_keys, via}``. ``via`` 는 공정 칸이 무엇으로 켜졌는지(``'sheet'`` ·
        ``'part_marks'`` · 옛 칸이면 None). 카드를 안 쓴 공정은 칸이 켜져 있으면 모든 도면이 완료다.
    """
    marks = list(marks)
    all_keys = sheet_keys(sd, marks, factory=factory)
    sheets = _scoped(all_keys, keys)
    uses = part in parts_in_use(sd, marks)
    step_on = step_done_map(sd).get(part, False)
    via = _stored_step(sd, part).get("via") if step_on else None
    if uses and all_keys:
        rows = marks_by_part(marks).get(part, {})
        left = [k for k in sheets if not mark_finished(part, getattr(rows.get(k), "state", None))]
        done = not left
    else:  # 카드를 안 썼거나 도면이 없으면 공정 칸이 기준이다
        left = [] if step_on else list(sheets)
        done = step_on
    return {"uses_cards": uses, "done": done, "done_n": len(sheets) - len(left), "total_n": len(sheets),
            "left_keys": left, "via": via}


def part_done(sd: Any, marks: Iterable[Any], part: str, *, factory: Optional[int] = None) -> bool:
    """그 공정이 실제로 끝났는지. 제작 완료 · 검수 순서 · 날짜 줄이 같이 쓴다."""
    return bool(part_progress(sd, marks, part, factory=factory)["done"])


def complete_state(sd: Any, marks: Iterable[Any], *, factory: Optional[int] = None,
                   keys: Optional[Iterable[str]] = None) -> dict[str, Any]:
    """[제작 완료]를 누를 수 있는지. ``factory`` 를 주면 그 공장의 제작 완료, ``keys`` 를 주면 그 날짜 묶음의 완료를 본다.

    * 카드를 안 쓴 주문은 공정 칸으로 본다. 칸을 하나도 안 켰으면 막지 않고, 하나라도 켰으면 네 칸이 모두 켜져야 한다. 칸은 주문에
      하나뿐이라 날짜나 공장으로 나눌 수 없다.
    * 카드를 쓴 주문은 칸을 안 켰어도 네 공정이 모두 실제로 끝나야 한다. 카드와 손 체크가 섞여도 된다.
    * 카드를 썼는지는 :func:`parts_in_use` 로 본다.

    Returns:
        ``{ready, left: {공정: 남은 도면 수}, missing_steps: [{key, label}], uses_cards, sheets}``.
    """
    marks = list(marks)
    if keys is not None:
        keys = [str(k) for k in keys]
    sheets = len(_scoped(sheet_keys(sd, marks, factory=factory), keys))  # '도면 없음' 카드도 한 장으로 세야 막힘 글이 "도면이 없어요"가 되지 않는다
    if not parts_in_use(sd, marks):
        missing = production_steps_missing(sd)
        return {"ready": not missing, "left": {m["key"]: sheets for m in missing}, "missing_steps": missing,
                "uses_cards": False, "sheets": sheets}
    missing, left = [], {}
    for part, label in PRODUCTION_WORK_STEP_DEFS:
        progress = part_progress(sd, marks, part, factory=factory, keys=keys)
        if not progress["done"]:
            missing.append({"key": part, "label": label})
            left[part] = len(progress["left_keys"])
    return {"ready": not missing, "left": left, "missing_steps": missing, "uses_cards": True, "sheets": sheets}


def complete_ready(sd: Any, marks: Iterable[Any], *, keys: Optional[Iterable[str]] = None) -> bool:
    """[제작 완료]를 누를 수 있는지. 제작 완료 API · 일반 단계 쓰기 · 작업 시트 · 공정 API 가 같은 판정을 쓴다."""
    return bool(complete_state(sd, marks, keys=keys)["ready"])


def complete_block_body(sd: Any, marks: Iterable[Any]) -> Optional[dict[str, Any]]:
    """[제작 완료]가 막히면 409 로 보낼 본문, 되면 None.

    카드를 안 쓴 주문은 ``steps.production_complete_block_body`` 의 글을 그대로 쓴다. 카드를 쓴 주문은 같은 꼴에 ``left`` 를 더하고
    글은 "미완료가 있어요 — 재단 1장 · 검수 3장", 도면이 없으면 :data:`NO_DRAWINGS_MESSAGE` 다.
    """
    marks = list(marks)
    state = complete_state(sd, marks)
    if state["ready"]:
        return None
    if not state["uses_cards"]:
        return production_complete_block_body(sd)
    missing = state["missing_steps"]
    if not state["sheets"]:
        message = NO_DRAWINGS_MESSAGE
    else:
        message = f"{CARDS_LEFT_MESSAGE} — " + " · ".join(f"{m['label']} {state['left'][m['key']]}장" for m in missing)
    return {"success": False, "code": STEPS_INCOMPLETE_CODE, "message": message, "missing_steps": missing,
            "left": state["left"]}


def inspect_left(sd: Any, marks: Iterable[Any], key: str) -> list[dict[str, Any]]:
    """그 도면에서 검수보다 먼저 끝나야 하는데 아직인 공정들. 비면 검수할 수 있다.

    카드를 쓴 공정은 그 도면의 표시로, 안 쓴 공정은 공정 칸으로 본다.

    Returns:
        ``[{part, label, holder}]``. ``holder`` 는 작업하는 사람 이름(둘까지 + "외 n")이고 아무도 없으면 None.
    """
    marks = list(marks)
    used = parts_in_use(sd, marks)
    rows = marks_by_part(marks)
    done = step_done_map(sd)
    out: list[dict[str, Any]] = []
    for part in INSPECT_PREREQ_PARTS:
        row = rows.get(part, {}).get(key)
        state = str(getattr(row, "state", None) or MARK_STATE_NONE)
        finished = mark_finished(part, state) if part in used else done.get(part, False)
        if not finished:
            people = _mark_crew.names(_mark_crew.crew_of(row)) if state == MARK_STATE_NEED else []
            out.append({"part": part, "label": PRODUCTION_PART_LABELS[part], "holder": _mark_crew.name_line(people) or None})
    return out


def inspect_ready(sd: Any, marks: Iterable[Any], key: str) -> bool:
    """그 도면을 검수할 수 있는지(:data:`INSPECT_PREREQ_PARTS` 가 모두 끝났다)."""
    return not inspect_left(sd, marks, key)


def parts_progress(sd: Any, marks: Iterable[Any]) -> dict[str, dict[str, Any]]:
    """네 공정의 진행을 한 번에 준다. 화면에 싣는 값이라 ``left_keys`` 는 수만 남긴다."""
    marks = list(marks)
    out: dict[str, dict[str, Any]] = {}
    for part in PRODUCTION_PART_KEYS:
        progress = part_progress(sd, marks, part)
        out[part] = {k: progress[k] for k in ("uses_cards", "done", "done_n", "total_n", "via")}
        out[part]["left_n"] = len(progress["left_keys"])
    return out


def step_per_sheet_message(request: Any = None) -> str:
    """도면이 있는 주문의 공정 칸 켜기 거절 글을 보는 기기에 맞춰 고른다.

    마우스를 쓰는 기기(쿠키 ``foms_ptr=fine``)면 PC 글, 그 밖이거나 모르면 태블릿 글이다. ``request`` 가 없으면 지금 요청을 본다.
    """
    return STEP_PER_SHEET_MESSAGE_PC if pointer_hint(request) == "fine" else STEP_PER_SHEET_MESSAGE


def step_api_extras(sd: Any, marks: Iterable[Any]) -> dict[str, Any]:
    """공정 API 와 작업 시트가 더 싣는 값. 확정 도면 수와 공정별 진행이다.

    도면이 있는 주문은 ``per_sheet`` 에 거절 글을 함께 실어, 화면이 요청을 보내지 않고도 까닭을 보인다.

    Returns:
        ``{sheets, parts: {공정: {uses_cards, done, done_n, total_n, left_n, via}}[, per_sheet]}``.
    """
    marks = list(marks)
    out: dict[str, Any] = {"sheets": len(current_keys(sd)), "parts": parts_progress(sd, marks)}
    if per_sheet_only(sd):
        out["per_sheet"] = step_per_sheet_message()
    return out
