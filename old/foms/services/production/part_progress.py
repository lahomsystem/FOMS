"""생산 파트 진행 — 카드를 쓴 파트 · 파트 실제 완료 · 제작 완료 될 수 있나 · 검수 준비됨(설계서 2026-11-23 §4-1 ~ §4-3 · §4-7).

**순수 계산 · 쿼리 0** — 부르는 쪽이 그 주문의 표시 줄(``ProductionPartMark`` ORM 줄 또는 같은 모양 — ``part`` ·
``drawing_key`` · ``state`` · ``picked_by_name`` 을 읽는다)을 넘긴다. 제작 완료 API · 일반 단계 쓰기(단건 · 일괄 · 칸 고치기) ·
작업 시트 · 공정 API · 파트 카드 쓰기가 모두 이 모듈 하나로 판정한다(같은 주문에 같은 답).

낱말(§4-1):

* **카드를 쓴 파트** = 그 파트 표시 줄 중 상태가 NONE 이 아닌 줄이 하나라도 있다(옛 판 key 줄 포함). 맡았다 취소해
  NONE 만 남으면 안 쓴 것이다.
* **장이 완료됐다** = 재단은 DONE · BASIC, 그 밖 파트는 DONE.
* **파트가 실제로 완료됐다** = 카드를 쓴 파트면 지금 확정 도면 장이 모두 완료, 카드를 안 쓴 파트면 그 파트 공정 칸이
  체크됨. 지금 장이 0장이면 카드를 썼어도 칸이 기준이다(§4-3 끝).

**'도면 없음' 주문 카드**(설계서 2026-11-28-production-my-steps-flow §3-5 · 답 11): 확정 도면이 0장인 주문에 key
:data:`~foms.services.production.part_constants.ORDER_CARD_KEY` 줄이 하나라도 있으면(상태 무관 — 완료 취소로 미정이 된 줄도) 그 주문의
장 목록은 ``['@order']`` 한 장이다(:func:`sheet_keys`). 확정 도면이 0장이면 ``@order`` 줄이 있든 없든 '카드를 쓴 파트'는 미정이 아닌
``@order`` 줄이 있는 파트뿐이다(:func:`parts_in_use` — ``@order`` 를 안 쓴 파트는 지금처럼 공정 칸이 기준, 도면이 n → 0장이 된 주문의
옛 판 key 줄은 세지 않는다). :func:`current_keys` ·
:func:`per_sheet_only` 는 그대로 진짜 확정 도면만 본다(``@order`` 를 넣으면 반장 손 체크가 ``STEP_PER_SHEET`` 로 막힌다).

``factory``(3단계 2공장, §4-14): 공장을 주면 **그 공장 장만** 센다 — 장의 공장은
:func:`foms.services.orders.drawing_factory.current_factories` 한 곳(쿼리 0). '카드를 쓴 파트'는 주문 단위 그대로(공정 칸이
주문에 하나 — C8)라, 카드를 안 쓴 파트는 주문 칸 체크가 두 공장 모두에 통한다. 공장을 안 주면(None) 지금 그대로 주문 전체다.
"""

from __future__ import annotations

from typing import Any, Iterable, Optional

from foms.services.drawing_confirm_cleanup import resolve_final_drawing_files
from foms.services.feature_flags import pointer_hint
from foms.services.production import mark_crew as _mark_crew
from foms.services.production.factory_constants import DEFAULT_FACTORY
from foms.services.production.part_constants import (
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
from foms.services.production.steps import (
    PRODUCTION_WORK_STEP_DEFS,
    REWORK_KEYS,
    STEPS_INCOMPLETE_CODE,
    production_complete_block_body,
    production_steps_missing,
    rework_pick,
    step_done_map,
)

#: 검수 앞 파트(§4-7 — 그 장의 이 둘이 완료돼야 검수를 맡는다). 엣지는 보기만 하는 파트라 빠졌다(사장님 2026-12-10).
INSPECT_PREREQ_PARTS: tuple[str, ...] = (PART_CUT, PART_ASSEMBLE)
#: 카드를 쓴 주문의 막힘 글 머리(새 글, §4-3) — 뒤에 "재단 1장 · 검수 3장".
CARDS_LEFT_MESSAGE = "미완료가 있어요"
#: 카드를 쓴 주문인데 지금 확정 도면이 0장(새 글, §4-3 끝) — 칸이 기준이다. 0장 주문은 옛 판 줄을 세지 않으므로(:func:`parts_in_use`)
#: 지금은 도면을 골라 수정 제작 중인 주문이 0장이 됐을 때만 나온다(n → 0장 주문은 카드를 안 쓴 주문 글 — 2026-11-28 ⓑ 검토 3).
NO_DRAWINGS_MESSAGE = "도면이 없어요 — 공정 칸을 완료로 처리하거나 관리자에게 말해 주세요."
#: 공정 칸을 손으로 켜(그 파트를 통째로 완료) 되는 확정 도면 장 수 상한 — 넘으면 도면 화면에서(사장님 2026-11-27 "도면 두 장 이상이면
#: 막기" → 같은 날 "도면이 주, 작업 시트는 보기": "도면이 한 장뿐인 주문도 박반장이 도면 화면에서 [재단 완료]를 누릅니다. 도면이 아예 없는
#: 주문만 지금처럼 칸을 누릅니다."). 0 = 도면이 한 장이라도 있으면 막는다. 장 수 = :func:`current_keys`(주문 전체 — 2공장 장 포함).
WHOLE_STEP_MAX_SHEETS = 0
#: 그때의 거절 글 — 공정 API 409 ``STEP_PER_SHEET`` · 작업 시트 칸 아래(낡은 화면) · '남은 공정' 판 막힘 칸이 같이 쓴다. 장 수와 상관없는
#: 한 글(옛 글 "…도면 화면에서 한 장씩 완료해 주세요."는 1장 주문에 안 맞아 바꿨다 · '도면 화면'은 날짜 장 단추 이름으로 — 답 212).
#: 태블릿 · 폰 · 모르는 기기 글. PC 는 :data:`STEP_PER_SHEET_MESSAGE_PC` — 고르기는 :func:`step_per_sheet_message` 한 곳.
STEP_PER_SHEET_MESSAGE = "도면이 있는 주문은 [도면으로 보기]에서 완료해 주세요."
#: PC(마우스 기기) 글 — PC 에는 [도면으로 보기] 단추가 없고, 공정 칸을 누르면 여는 도면 목록 창에서 장마다 [완료 처리]를 누른다
#: (사장님 2026-12-02 답 242 (나) "PC 에서는 '도면 목록 창에서 완료해 주세요'로").
STEP_PER_SHEET_MESSAGE_PC = "도면이 있는 주문은 도면 목록 창에서 완료해 주세요."


def mark_finished(part: str, state: Optional[str]) -> bool:
    """장 하나가 그 파트에서 완료인지 — 재단은 DONE · BASIC, 그 밖 파트는 DONE.

    Args:
        part: 파트 key.
        state: 표시 상태(None = 줄 없음).

    Returns:
        완료면 True.
    """
    if part in BASIC_ALLOWED_PARTS:
        return state in (MARK_STATE_DONE, MARK_STATE_BASIC)
    return state == MARK_STATE_DONE


def cards_used(marks: Iterable[Any]) -> set[str]:
    """카드를 쓴 파트들 — 상태가 NONE 이 아닌 표시 줄이 하나라도 있는 파트(옛 판 key 줄 포함).

    Args:
        marks: 한 주문의 표시 줄들.

    Returns:
        파트 key 집합.
    """
    return {str(getattr(m, "part", "")) for m in marks
            if getattr(m, "part", None) in PRODUCTION_PART_KEYS
            and str(getattr(m, "state", None) or MARK_STATE_NONE) != MARK_STATE_NONE}


def order_card_parts(marks: Iterable[Any]) -> set[str]:
    """'도면 없음' 카드를 쓴 파트들 — 미정이 아닌 ``@order`` 줄이 있는 파트(:func:`cards_used` 를 ``@order`` 줄에만)."""
    return cards_used(m for m in marks if getattr(m, "drawing_key", None) == ORDER_CARD_KEY)


def parts_in_use(sd: Any, marks: Iterable[Any]) -> set[str]:
    """이 주문에서 카드로 보는 파트들 — 진행 · 제작 완료 · 검수 순서 · 손 체크 문 · 공정 칸 동기화가 같이 읽는 한 자리.

    :func:`cards_used` + 수정 제작 규칙(설계서 2026-11-28 흐름 셋 §2-3): 다시 만들 도면을 골라 수정 제작 중인 주문은 **네 파트 모두**
    도면을 쓰는 파트다 — 고른 도면의 표시가 전부 미정이어도 공정 칸 규칙으로 떨어지지 않는다(고른 도면이 끝나야 제작 완료).

    확정 도면이 0장이면 늘 :func:`order_card_parts`(미정이 아닌 ``@order`` 줄의 파트 — ``@order`` 줄이 없으면 빈 집합)다. 도면이
    n → 0장이 된 주문의 옛 판 key 줄은 세지 않는다 — 세면 공정 칸이 켜진 파트가 손 체크로 안 보여 '도면 없음' 카드를 담을 수 있고,
    담는 순간 칸 맞추기가 켜진 칸을 끈다(2026-11-28 ⓑ 검토 3).

    Args:
        sd: 주문 ``structured_data``(읽기만).
        marks: 한 주문의 표시 줄들.

    Returns:
        파트 key 집합.
    """
    if rework_pick(sd, REWORK_KEYS):
        return set(PRODUCTION_PART_KEYS)
    marks = list(marks)
    if not resolve_final_drawing_files(sd if isinstance(sd, dict) else {}):  # 0장 — @order 를 안 쓴 파트는 공정 칸이 기준
        return order_card_parts(marks)
    return cards_used(marks)


def current_keys(sd: Any, *, factory: Optional[int] = None) -> list[str]:
    """지금 확정 도면 장 key 들(화면 순서) — :func:`resolve_final_drawing_files` 하나. ``factory`` 를 주면 그 공장 장만(§4-14).

    Args:
        sd: 주문 ``structured_data``(읽기만).
        factory: 1 · 2 또는 None(주문 전체).

    Returns:
        장 key 목록(도면 번호 순).
    """
    sd = sd if isinstance(sd, dict) else {}
    if factory is None:
        return [entry["key"] for entry in resolve_final_drawing_files(sd)]
    return [entry["key"] for entry, f in _drawing_factory.current_factories(sd) if f == factory]


def order_card_mode(sd: Any, marks: Iterable[Any]) -> bool:
    """주문 카드로 보는 주문인지 — 확정 도면이 0장이고 ``@order`` 줄이 하나라도 있다(상태 무관, 쿼리 0)."""
    sd = sd if isinstance(sd, dict) else {}
    return not resolve_final_drawing_files(sd) and any(getattr(m, "drawing_key", None) == ORDER_CARD_KEY for m in marks)


def sheet_keys(sd: Any, marks: Iterable[Any], *, factory: Optional[int] = None) -> list[str]:
    """진행 · 공정 칸 맞추기 · 칸 아래 이름이 세는 장 key — 지금 확정 도면 key(:func:`current_keys`), 확정 도면이 0장이고 ``@order`` 줄이
    있으면 ``['@order']``(주문 카드 한 장 — 1공장 장이다, 2공장을 고르면 빈 목록).

    Args:
        sd: 주문 ``structured_data``(읽기만).
        marks: 그 주문 표시 줄들.
        factory: 1 · 2 또는 None(주문 전체).
    """
    marks = list(marks)
    if not order_card_mode(sd, marks):
        return current_keys(sd, factory=factory)
    return [ORDER_CARD_KEY] if factory in (None, DEFAULT_FACTORY) else []


def per_sheet_only(sd: Any) -> bool:
    """공정 칸 통째 켜기가 막힌 주문인지 — 확정 도면이 :data:`WHOLE_STEP_MAX_SHEETS` 장보다 많다(= 1장 이상, 공정 API 문 · '남은 공정'
    판 · PC [모두 완료 처리] · 작업 시트 보기 줄이 같은 한 판정). 끄기 · 도면 → 공정 칸 동기화(``part_steps_sync``)와는 상관없다."""
    return len(current_keys(sd)) > WHOLE_STEP_MAX_SHEETS


def marks_by_part(marks: Iterable[Any]) -> dict[str, dict[str, Any]]:
    """파트 → (장 key → 표시 줄). 모르는 파트는 버린다."""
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
    """``keys`` 를 주면 장 목록을 그 안으로 줄인다(순서는 ``all_keys`` 그대로) — None 이면 그대로."""
    if keys is None:
        return all_keys
    wanted = {str(k) for k in keys}
    return [k for k in all_keys if k in wanted]


def part_progress(sd: Any, marks: Iterable[Any], part: str, *, factory: Optional[int] = None,
                  keys: Optional[Iterable[str]] = None) -> dict[str, Any]:
    """한 파트의 진행 — 날짜 줄 "재단 3/5" · 작업 시트 "카드 3/5 · 2장 미완료" · 막힘 ``left`` 가 같은 값을 쓴다.

    Args:
        sd: 주문 ``structured_data``(읽기만).
        marks: 그 주문 표시 줄들(네 파트 섞여도 된다).
        part: 파트 key.
        factory: 1 · 2(그 공장 장만) 또는 None(주문 전체).
        keys: 날짜 묶음의 장 key(설계서 2026-12-17 §7) — 주면 그 장만 센다. 주문에 장이 있는데 묶음 몫이 0장이면 남은 장이
            없으니 완료다(공정 칸으로 떨어지지 않는다). None 이면 지금과 같다.

    Returns:
        ``{uses_cards, done, done_n, total_n, left_keys, via}`` — ``via`` 는 저장된 공정 칸의 표지
        (``'sheet'`` · ``'part_marks'`` · 옛 칸이면 None). 카드를 안 쓴 파트는 칸이 체크됐으면 모든 장이 완료다. 주문 카드 주문은
        장이 ``@order`` 한 장(:func:`sheet_keys` — "재단 0/1").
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
    else:  # 카드를 안 쓴 파트 · 지금 장 0장 = 칸이 기준
        left = [] if step_on else list(sheets)
        done = step_on
    return {"uses_cards": uses, "done": done, "done_n": len(sheets) - len(left), "total_n": len(sheets),
            "left_keys": left, "via": via}


def part_done(sd: Any, marks: Iterable[Any], part: str, *, factory: Optional[int] = None) -> bool:
    """파트가 실제로 완료됐는지(§4-1) — 제작 완료 · 검수 순서 · 날짜 줄이 같이 쓰는 한 함수."""
    return bool(part_progress(sd, marks, part, factory=factory)["done"])


def complete_state(sd: Any, marks: Iterable[Any], *, factory: Optional[int] = None,
                   keys: Optional[Iterable[str]] = None) -> dict[str, Any]:
    """[제작 완료]를 누를 수 있는지(§4-3 — 한 공장 주문) · 공장을 주면 그 공장 제작 완료를 누를 수 있는지(§4-14).

    * 카드를 안 쓴 주문은 지금 규칙 그대로(:func:`production_steps_missing` — 칸을 하나도 안 켰으면 막지 않고,
      하나라도 켰으면 4칸 모두).
    * 카드를 쓴 주문은 네 파트가 모두 '실제 완료'여야 한다(카드 · 손 체크 섞여도 된다). 칸을 안 켜도 막는다.
    * '카드를 쓴'은 :func:`parts_in_use` 하나 — 확정 도면이 0장인 주문은 ``@order`` 줄만 센다(도면이 n → 0장이 된 주문의 옛 판 줄만
      있으면 카드를 안 쓴 주문 = 위 칸 규칙, 2026-11-28 ⓑ 검토 3).

    Args:
        sd: 주문 ``structured_data``(읽기만).
        marks: 그 주문 표시 줄들(없으면 빈 것 — 카드를 안 쓴 주문).
        factory: 1 · 2(그 공장 장만 — 카드를 안 쓴 주문 · 파트는 주문 칸 그대로) 또는 None(주문 전체).
        keys: 날짜 묶음의 완료에 드는 장 key(설계서 2026-12-17 §7 · §13-2) — 주면 그 장만 본다. 카드를 안 쓴 주문은 칸이 주문에
            하나뿐이라 날짜로 못 나누므로 지금 주문 규칙 그대로다(§13-3). None 이면 지금과 같다.

    Returns:
        ``{ready, left: {part: 남은 장 수}, missing_steps: [{key, label}], uses_cards, sheets}``.
    """
    marks = list(marks)
    if keys is not None:
        keys = [str(k) for k in keys]
    sheets = len(_scoped(sheet_keys(sd, marks, factory=factory), keys))  # 주문 카드 주문은 1(막힘 글이 "도면이 없어요" 대신 "재단 1장")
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
    """[제작 완료]를 누를 수 있는지 — 제작 완료 API · 일반 단계 쓰기 · 작업 시트 · 공정 API 가 같이 쓰는 한 판정.

    ``keys`` 를 주면 그 날짜 묶음 장만 본다(:func:`complete_state`)."""
    return bool(complete_state(sd, marks, keys=keys)["ready"])


def complete_block_body(sd: Any, marks: Iterable[Any]) -> Optional[dict[str, Any]]:
    """[제작 완료]가 막히면 거절 본문(409 로 보낼 것), 되면 None — :func:`complete_state` 하나로.

    카드를 안 쓴 주문은 지금 글 · 꼴 그대로(:func:`~foms.services.production.steps.production_complete_block_body` 를
    부른다 — "검수까지 끝나야 … (남은 공정: …)"). 카드를 쓴 주문은 같은 꼴 ``{success, code, message, missing_steps}`` 에
    ``left`` 를 더하고 글은 "미완료가 있어요 — 재단 1장 · 검수 3장", 확정 도면이 0장이면 "도면이 없어요 — …"(주문 카드 주문은 장이
    ``@order`` 한 장이라 앞 꼴 "미완료가 있어요 — 엣지 1장". 옛 판 줄만 남은 0장 주문은 카드를 안 쓴 주문 글).

    Args:
        sd: 주문 ``structured_data``(읽기만).
        marks: 그 주문 표시 줄들(비면 카드를 안 쓴 주문).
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
    """장 ``key`` 의 검수 앞 파트 중 아직 미완료인 것(§4-7) — 비면 검수 준비됨.

    카드를 쓴 파트는 그 장의 표시로, 카드를 안 쓴 파트는 공정 칸 체크로 본다(칸이 체크됐으면 모든 장 완료).

    Returns:
        ``[{part, label, holder}]`` — ``holder`` 는 그 장 작업하는 사람 이름 줄(칸 꼴 — 둘까지 + "외 n", 아무도 없으면
        None = 미정, multi-holder Q20). 문장 속 "외 n명" 꼴은 부르는 쪽이 표시 줄에서 만든다(``part_mark_gates``).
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
    """장 ``key`` 를 검수할 수 있는지 — 재단 · 조립이 그 장에서 모두 완료(§4-7, 엣지는 보기만)."""
    return not inspect_left(sd, marks, key)


def parts_progress(sd: Any, marks: Iterable[Any]) -> dict[str, dict[str, Any]]:
    """네 파트 진행을 한 번에 — 공정 API · 작업 시트가 화면에 싣는 값(``left_keys`` 는 뺀 수만)."""
    marks = list(marks)
    out: dict[str, dict[str, Any]] = {}
    for part in PRODUCTION_PART_KEYS:
        progress = part_progress(sd, marks, part)
        out[part] = {k: progress[k] for k in ("uses_cards", "done", "done_n", "total_n", "via")}
        out[part]["left_n"] = len(progress["left_keys"])
    return out


def step_per_sheet_message(request: Any = None) -> str:
    """도면이 있는 주문의 공정 칸 켜기 거절 글 — 보는 기기에 맞춘다(사장님 2026-12-02 답 242 (나)).

    PC = 마우스 기기(쿠키 ``foms_ptr=fine`` — 생산 화면 PC 꼴 ``pc_view.production_screen_flags`` 와 같은 판정, 쿠키 읽기는
    :func:`~foms.services.feature_flags.pointer_hint` 한 곳)면 "도면 목록 창에서", 태블릿 · 폰 · 모르는 기기(요청 밖 포함)는 옛 글
    "[도면으로 보기]에서". 공정 API 409 · '남은 공정' 막힘 칸(:func:`~part_mark_gates.step_cell_gate`) · 작업 시트 자료(:func:`step_api_extras`)가 같이 쓴다.

    Args:
        request: 요청(없으면 지금 요청 문맥 — 문맥이 없으면 모르는 기기).

    Returns:
        :data:`STEP_PER_SHEET_MESSAGE_PC` 또는 :data:`STEP_PER_SHEET_MESSAGE`.
    """
    return STEP_PER_SHEET_MESSAGE_PC if pointer_hint(request) == "fine" else STEP_PER_SHEET_MESSAGE


def step_api_extras(sd: Any, marks: Iterable[Any]) -> dict[str, Any]:
    """공정 API · 작업 시트가 더 싣는 값 — 확정 도면 장 수(반장 손 체크 확인 창 "도면 5장이 모두 …") · 파트 진행.

    도면이 있는 주문(:func:`per_sheet_only`)은 ``per_sheet`` = 거절 글(보는 기기 글 — :func:`step_per_sheet_message`)을 더 싣는다 —
    작업 시트 · 옆 시트가 칸을 켜기 전에 요청 없이 글을 보인다(도면 0장 주문은 지금 자료 그대로).

    Returns:
        ``{sheets, parts: {part: {uses_cards, done, done_n, total_n, left_n, via}}[, per_sheet]}``.
    """
    marks = list(marks)
    out: dict[str, Any] = {"sheets": len(current_keys(sd)), "parts": parts_progress(sd, marks)}
    if per_sheet_only(sd):
        out["per_sheet"] = step_per_sheet_message()
    return out


# 장의 공장(3단계) — ``drawing_factory`` 가 이 모듈의 :func:`cards_used` 를 맨 위에서 import 한다(서로 부름). 그래서 모든 정의 뒤
# 모듈 끝에서 붙인다: 어느 쪽을 먼저 import 해도 함수가 불릴 때는 둘 다 다 읽혀 있다. 함수 안 지연 import 는 늘리지 않는다(레이어 래칫).
import foms.services.orders.drawing_factory as _drawing_factory  # noqa: E402
