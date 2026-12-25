"""첫 화면 공정 칸 아래에 적는 이름(하는 사람 · 끝낸 사람)과 남은 도면 글을 만든다."""

from __future__ import annotations

import datetime
from typing import Any, Iterable, Optional

from foms.areas.production_base.service import mark_crew as mc
from foms.areas.production_base.service.lang import KO, inner, t
from foms.areas.production_base.service.part_constants import (
    MARK_STATE_NEED,
    PRODUCTION_PART_LABELS,
)
from foms.areas.production_base.service.part_progress import (
    marks_by_part,
    part_progress,
    sheet_keys,
)
from foms.services.datetime_kst import format_datetime_kst

#: 맡은 사람이 없을 때 칸 아래에 적는 글.
HOLDER_NONE = "미정"


def kst_day(value: Optional[datetime.datetime]) -> Optional[datetime.date]:
    """DB 시각(UTC naive)을 한국 날짜로 바꾼다(없으면 None)."""
    text = format_datetime_kst(value, "%Y-%m-%d") if value is not None else None
    return datetime.date.fromisoformat(text) if text else None


def since_text(picked_at: Optional[datetime.datetime], today: datetime.date, lang: str = KO) -> str:
    """밤을 넘겨 맡고 있을 때 붙이는 글. 오늘 맡았으면 빈 글, 어제면 "어제부터", 그 전이면 "11/20부터"."""
    day = kst_day(picked_at)
    if day is None or day >= today:
        return ""
    if day == today - datetime.timedelta(days=1):
        return t("어제부터", lang)
    return t("{md}부터", lang, md=f"{day.month}/{day.day}")


def handed_text(from_name: Optional[str], at: Optional[datetime.datetime], today: datetime.date, *,
                with_time: bool = True, lang: str = KO) -> str:
    """담당이 바뀐 것을 알리는 글. "(이름)에서 바뀜 14:20"(오늘) · "… · 어제" · "… · 11/20".

    ``from_name`` 이 없으면 빈 글이다. ``at`` 은 UTC naive 이고, ``with_time`` 을 끄면 오늘 바뀐 것에 시각을 붙이지 않는다(자리가 좁은
    태블릿 칸).
    """
    name = (from_name or "").strip()
    if not name:
        return ""
    head = t("{name}에서 바뀜", lang, name=name)
    day = kst_day(at)
    if day is None:
        return head
    if day >= today:
        return f"{head} {format_datetime_kst(at, '%H:%M')}" if with_time else head
    if day == today - datetime.timedelta(days=1):
        return f"{head} · {t('어제', lang)}"
    return f"{head} · {day.month}/{day.day}"


def _names_of(people: Iterable[tuple[Any, str]]) -> list[str]:
    seen: list[str] = []
    for _at, name in people:
        if name and name not in seen:
            seen.append(name)
    return seen


def _finishers(rows: Iterable[Any]) -> list[str]:
    """완료한 사람 이름을 늦게 완료한 차례로 준다. 같이 작업한 줄은 사람마다 넣고, 사람 목록이 없는 완료는 줄에 적힌 사람을 쓴다."""
    floor = datetime.datetime.min
    stamped: list[tuple[datetime.datetime, str]] = []
    for row in rows:
        crew = mc.crew_of(row)
        people = [(mc.from_iso(m.get("done_at")), str(m.get("done_name") or "").strip()) for m in crew if mc.is_done(m)]
        if not people:
            people = [(getattr(row, "done_at", None), str(getattr(row, "done_by_name", None) or "").strip())]
        stamped += [(at or floor, name) for at, name in people if name]
    out: list[str] = []
    for _at, name in reversed(sorted(stamped, key=lambda pair: pair[0])):
        if name not in out:
            out.append(name)
    return out


def _done_cell(keys: list[str], rows: dict[str, Any], progress: dict[str, Any], step: dict[str, Any],
               lang: str = KO) -> dict[str, Any]:
    """완료 칸. 카드로 완료했으면 마지막에 완료한 사람과 "외 n명", 손으로 체크했으면 체크한 사람을 적는다."""
    if progress["uses_cards"] and progress["total_n"]:
        names = _finishers(rows[k] for k in keys if k in rows)
        name, others = (names[0] if names else ""), names[1:]
    else:
        name, others = str(step.get("by") or "").strip(), []
    extra = [name] if name else []
    if others:
        extra.append(t("함께 완료한 사람 {names}", lang, names=", ".join(others)))
    return {"kind": "done", "name": name, "tail": t("외 {n}", lang, n=len(others)) if others else "", "old": False,
            "state": t("완료", lang), "extra": extra, "others": others}


def _workers(held: list[Any]) -> list[tuple[Optional[datetime.datetime], str]]:
    """하는 중인 줄에서 작업하는 사람을 ``(시작한 때, 이름)`` 으로, 먼저 시작한 차례로 준다."""
    people: list[tuple[Optional[datetime.datetime], str]] = []
    for row in held:
        crew = mc.crew_of(row)
        pairs = [(mc.from_iso(m.get("at")), str(m.get("name") or "").strip()) for m in crew]
        people += pairs or [(getattr(row, "picked_at", None), str(getattr(row, "picked_by_name", None) or "").strip())]
    return sorted(people, key=lambda pair: (pair[0] is None, pair[0] or datetime.datetime.min))


def _held_cell(held: list[Any], today: datetime.date, lang: str = KO) -> dict[str, Any]:
    """하는 중 칸. 먼저 시작한 사람을 적되 담당이 바뀐 도면이 있으면 넘겨받은 사람을 적고, "외 n명" · 바뀜 · 밤 넘김 글을 붙인다."""
    held = sorted(held, key=lambda r: (getattr(r, "picked_at", None) is None, getattr(r, "picked_at", None)))
    handed = [r for r in held if getattr(r, "handed_from_name", None)]
    handed.sort(key=lambda r: (getattr(r, "handed_at", None) is not None, getattr(r, "handed_at", None)))
    workers = _workers(held)
    lead_at, first = workers[0] if workers else (None, "")
    lead = handed[-1] if handed else held[0]
    name = (str(lead.picked_by_name or "").strip() if handed else first) or t("다른 사람", lang)
    others = [n for n in _names_of(workers) if n != name]
    since = since_text(getattr(lead, "picked_at", None) if handed else lead_at, today, lang)
    change = (handed_text(lead.handed_from_name, getattr(lead, "handed_at", None), today, with_time=False, lang=lang)
              if handed else "")
    extra = [t("{name} 작업 중", lang, name=name)] + [p for p in (change or since,) if p]
    if others:
        extra.append(t("함께 하는 사람 {names}", lang, names=", ".join(others)))
    return {"kind": "held", "name": name, "tail": t("바뀜", lang) if handed else (t("외 {n}", lang, n=len(others)) if others else ""),
            "old": bool(since) and not handed, "state": "", "extra": extra, "others": others,
            "change_tip": handed_text(lead.handed_from_name, getattr(lead, "handed_at", None), today) if handed else ""}


def part_holder(sd: Any, marks: list[Any], part: str, step: dict[str, Any], today: datetime.date,
                lang: str = KO, keys: Optional[list[str]] = None) -> dict[str, Any]:
    """공정 칸 하나 아래에 적을 이름과 글을 만든다.

    ``step`` 은 ``home_steps`` 의 한 칸이다(``by`` 가 손으로 체크한 사람). ``keys`` 는 날짜를 나눈 주문에서 그 날 몫 도면이고, 주면
    그 도면만 센다. ``lang`` 은 칸 글에만 쓰고 PC 마우스 글 ``tip`` 은 늘 한글이다.

    Returns:
        ``{kind: done|held|none, name, tail, old, label, aria, tip, progress}``. ``label`` 은 "재단" 이나 "재단 3/5",
        ``tip`` 은 카드를 쓴 공정에만 있다(없으면 None).
    """
    label = t(PRODUCTION_PART_LABELS[part], lang)
    progress = part_progress(sd, marks, part, keys=keys)
    only = set(keys) if keys is not None else None
    keys = [k for k in sheet_keys(sd, marks) if only is None or k in only]  # 도면이 없고 주문 카드가 있으면 ['@order'] 한 장이다
    rows = marks_by_part(marks).get(part, {})
    partial = progress["uses_cards"] and progress["total_n"] and not progress["done"]
    cell_label = f"{label} {progress['done_n']}/{progress['total_n']}" if partial else label
    if progress["done"]:
        cell = _done_cell(keys, rows, progress, step, lang)
    else:
        held = [rows[k] for k in keys if k in rows and rows[k].state == MARK_STATE_NEED]
        cell = _held_cell(held, today, lang) if held else {
            "kind": "none", "name": t(HOLDER_NONE, lang), "tail": "", "old": False, "state": "",
            "extra": [t("담당 {name}", lang, name=t(HOLDER_NONE, lang))], "others": []}
    left = len(progress["left_keys"])
    head = (f"{cell_label} · {t('{n}장 미완료', lang, n=left)}" if partial
            else (f"{label} {inner(cell['state'], lang)}" if cell["state"] else label))
    cell.update(label=cell_label, progress=progress, aria=" · ".join([head] + cell.pop("extra")),
                tip=_pc_tip(cell, f"{PRODUCTION_PART_LABELS[part]} {progress['done_n']}/{progress['total_n']}", left, partial))
    return cell


def _pc_tip(cell: dict[str, Any], label: str, left: int, partial: bool) -> Optional[str]:
    """PC 마우스 글. 카드를 쓴 공정이 아직 미완료면 남은 도면 수와 작업 중인 사람까지 적고, 그 밖에는 칸 이름대로 적는다."""
    if not partial:
        return None
    who = f"{cell['name']} 작업 중" if cell["kind"] == "held" else f"담당 {HOLDER_NONE}"
    tip = f"{label} · {left}장 미완료 · {who}"
    if cell.get("change_tip"):
        tip += f" · {cell['change_tip']}"
    if cell.get("others"):
        tip += " · 함께 하는 사람 " + ", ".join(cell["others"])
    return tip


def stage_miss(row: dict[str, Any], holders: list[dict[str, Any]], lang: str = KO) -> str:
    """단계 칸 둘째 줄. 지금 공정이 카드를 쓰고 미완료 도면이 있으면 "2장 미완료", 아니면 빈 글."""
    for step, cell in zip(row.get("home_steps") or [], holders):
        if step.get("done"):
            continue
        progress = cell["progress"]
        if row.get("home_stage") == f"{step['label']} 작업 중" and progress["uses_cards"] and progress["left_keys"] \
                and progress["total_n"]:
            return t("{n}장 미완료", lang, n=len(progress['left_keys']))
        return ""
    return ""


def stage_none(row: dict[str, Any], holders: list[dict[str, Any]], lang: str = KO) -> str:
    """지금 공정을 아무도 안 맡았으면 단계 글 대신 쓸 "조립 미정", 아니면 빈 글.

    '작업 중' 은 그 공정 차례라는 뜻인데 아무도 안 맡은 공정까지 하는 중으로 읽혀서 바꿔 적는다. 맡은 사람이 있는지는
    :func:`part_holder` 의 ``kind`` 로 보아 칸 아래 이름과 어긋나지 않게 한다.
    """
    for step, cell in zip(row.get("home_steps") or [], holders):
        if step.get("done"):
            continue
        if row.get("home_stage") == f"{step['label']} 작업 중" and cell["kind"] == "none":
            return t("{part} 미정", lang, part=t(step['label'], lang))
        return ""
    return ""


def attach_part_holders(rows: Iterable[dict[str, Any]], marks_by_order: dict[int, list[Any]],
                        today: datetime.date, lang: str = KO) -> None:
    """생산 단계 줄마다 ``part_holders``(공정 칸 넷과 같은 순서) · ``part_miss`` · ``stage_none`` 을 붙인다. DB 는 읽지 않는다.

    ``marks_by_order`` 는 ``part_marks_query.marks_by_order`` 가 준 꼴이다.
    """
    for row in rows:
        if row.get("home_view") != "prod" or not row.get("home_steps"):
            continue
        sd = row.get("structured_data") or {}
        marks = list(marks_by_order.get(int(row["id"]), []))
        group = row.get("date_group")  # 날짜를 나눈 줄이면 그 날 몫 도면만 센다
        keys = list(group["keys"]) if group and group.get("keys") else None
        holders = [part_holder(sd, marks, step["key"], step, today, lang, keys) for step in row["home_steps"]]
        row["part_holders"] = holders
        row["part_miss"] = stage_miss(row, holders, lang)
        row["stage_none"] = stage_none(row, holders, lang)
