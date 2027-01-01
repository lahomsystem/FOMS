"""확정 도면이 있는 주문의 작업 시트에서, 공정마다 진행 상황을 한 줄 글로 만든다."""

from __future__ import annotations

import datetime
from typing import Any, Collection, Optional

from foms.areas.production_base.service import mark_crew as mc
from foms.areas.production_base.service.part_card_state import hand_cell
from foms.areas.production_base.service.part_constants import (
    BASIC_ALLOWED_PARTS,
    MARK_STATE_BASIC,
    MARK_STATE_DONE,
    MARK_STATE_NEED,
    PRODUCTION_PART_LABELS,
    WORK_PART_KEYS,
    basic_word,
)
from foms.areas.production_base.service.part_holders import HOLDER_NONE
from foms.areas.production_base.service.part_progress import (
    current_keys,
    marks_by_part,
    part_progress,
    per_sheet_only,
)
from foms.areas.production_base.service.pc_sheet import stamp

#: 공정 칸을 손으로 켠 공정의 줄 끝에 붙는 글. 도면 카드와 PC 도면 목록도 같은 글을 쓴다.
HAND_NOTE = "작업 시트에서 완료"
TONE_OK = "ok"
TONE_RUN = "run"
TONE_MISS = "miss"
_FLOOR = datetime.datetime.min


def _people(rows: list[Any], *, done: bool) -> tuple[list[str], Any]:
    """(이름들, 시각). 완료는 늦게 끝낸 사람부터와 마지막 완료 시각, 작업 중은 먼저 시작한 사람부터와 맨 처음 시작한 시각이다.

    함께 작업한 줄은 ``crew`` 의 사람마다 세고, 목록이 없으면 줄에 적힌 한 사람을 쓴다. 같은 이름은 한 번만 넣는다.
    """
    pairs: list[tuple[Any, str]] = []
    for row in rows:
        crew = mc.crew_of(row)
        if done:
            got = [(mc.from_iso(m.get("done_at")), str(m.get("done_name") or "").strip()) for m in crew if mc.is_done(m)]
            got = got or [(getattr(row, "done_at", None), str(getattr(row, "done_by_name", None) or "").strip())]
        else:
            got = [(mc.from_iso(m.get("at")), str(m.get("name") or "").strip()) for m in crew if not mc.is_done(m)]
            got = got or [(getattr(row, "picked_at", None), str(getattr(row, "picked_by_name", None) or "").strip())]
        pairs += [(at, name) for at, name in got if name]
    pairs.sort(key=lambda p: p[0] or _FLOOR, reverse=done)
    names: list[str] = []
    for _at, name in pairs:
        if name not in names:
            names.append(name)
    return names, (pairs[0][0] if pairs else None)


def _who(names: list[str], at: Any, tail: str = "") -> str:
    """이름과 시각을 잇는다. 예: "홍길동 11/27 10:32", "홍길동 · 김철수 외 1 11/27 09:30부터 작업 중"."""
    when = stamp(at)
    return " ".join(p for p in (mc.name_line(names), f"{when}{tail}" if when else tail.strip()) if p)


def _line(part: str, text: str, tone: str, *, done: bool, hand: bool = False) -> dict[str, Any]:
    label = PRODUCTION_PART_LABELS[part]
    return {"key": part, "label": label, "text": text, "rest": text[len(label) + 1:], "tone": tone, "done": done, "hand": hand}


def idle_line(part: str) -> dict[str, Any]:
    """아무도 손대지 않은 공정의 줄. 예: "재단 미정". 손으로 켠 칸을 끈 뒤에도 이 줄을 보인다."""
    return _line(part, f"{PRODUCTION_PART_LABELS[part]} {HOLDER_NONE}", TONE_MISS, done=False)


def step_line(sd: Any, marks: list[Any], part: str, today: Optional[datetime.date] = None,
              keys: Optional[Collection[str]] = None) -> dict[str, Any]:
    """공정 하나의 진행 줄.

    ``keys`` 를 주면 그 도면만 세고, 다 끝났을 때도 "1/1 완료" 처럼 센 장수를 적는다.

    Returns:
        ``{key, label, text, rest, tone, done, hand[, off]}``. ``text`` 는 줄 전체("재단 2/3 완료 · 홍길동 11/27 09:30부터 작업 중"),
        ``rest`` 는 공정 이름을 뺀 나머지다. ``hand`` 는 손으로 켠 칸인지이고, 그때만 끈 뒤의 줄 ``off`` 가 함께 있다.
    """
    label = PRODUCTION_PART_LABELS[part]
    hand = hand_cell(sd, marks, part)
    if hand is not None:  # 화면이 칸을 끈 뒤 다시 묻지 않고 줄을 바꾸도록 ``off`` 도 준다
        when = stamp(_step_at(sd, part))
        text = f"{hand['text']}{f' {when}' if when else ''} · {HAND_NOTE}"
        return {**_line(part, text, TONE_OK, done=True, hand=True), "off": idle_line(part)}
    progress = part_progress(sd, marks, part, keys=keys)
    rows = [r for k, r in marks_by_part(marks).get(part, {}).items() if k in set(current_keys(sd) if keys is None else keys)]
    finished = [r for r in rows if str(getattr(r, "state", "")) == MARK_STATE_DONE]
    held = [r for r in rows if str(getattr(r, "state", "")) == MARK_STATE_NEED]
    basic = sum(1 for r in rows if part in BASIC_ALLOWED_PARTS and str(getattr(r, "state", "")) == MARK_STATE_BASIC)
    extra = [f"{basic_word(part)} {basic}장"] if basic else []  # 예: 재단 "기본 2장", 조립 "조립 없음 2장"
    handed = sum(1 for r in rows if getattr(r, "handed_from_name", None))
    tail = [f"바뀜 {handed}"] if handed else []  # 담당이 바뀐 도면 수. ``sheet_parts.step_note`` 와 같은 꼴이다
    if progress["done"]:
        names, at = _people(finished, done=True)
        who = _who(names, at)
        counted = f"{progress['done_n']}/{progress['total_n']} " if keys is not None else ""
        return _line(part, " · ".join([f"{label} {counted}완료", *extra, *([who] if who else []), *tail]), TONE_OK, done=True)
    head = f"{label} {progress['done_n']}/{progress['total_n']} 완료" if progress["done_n"] else label
    if held:
        names, at = _people(held, done=False)
        who = _who(names or ["다른 사람"], at, "부터 작업 중") if at else _who(names or ["다른 사람"], None, " 작업 중")
        if not progress["done_n"]:
            return _line(part, " · ".join([f"{head} {who}", *tail]), TONE_RUN, done=False)
        return _line(part, " · ".join([head, *extra, who, *tail]), TONE_RUN, done=False)
    if not progress["done_n"]:
        return idle_line(part)
    return _line(part, " · ".join([head, *extra, HOLDER_NONE, *tail]), TONE_MISS, done=False)


def _step_at(sd: Any, part: str) -> Any:
    production = sd.get("production") if isinstance(sd, dict) else None
    for step in (production or {}).get("steps") or [] if isinstance(production, dict) else []:
        if isinstance(step, dict) and step.get("key") == part:
            return step.get("at")
    return None


def sheet_step_lines(sd: Any, marks: list[Any], today: datetime.date) -> Optional[dict[str, dict[str, Any]]]:
    """재단 · 조립 · 검수 세 공정의 진행 줄(공정 → 줄). 확정 도면이 없는 주문은 None 이고 화면은 체크 칸을 쓴다.

    공정 칸을 손으로 켤 수 없는 주문과 같은 판정(:func:`~foms.areas.production_base.service.part_progress.per_sheet_only`)을 쓴다.
    """
    if not per_sheet_only(sd):
        return None
    marks = list(marks)
    return {part: step_line(sd, marks, part, today) for part in WORK_PART_KEYS}  # 엣지는 보기만 하는 공정이라 줄이 없다
