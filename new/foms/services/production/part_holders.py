"""날짜 줄 · PC 줄 공정 네 칸 아래 이름(설계서 2026-11-23 §4-10 B8 · §4-11 B12) — 순수 계산, 쿼리 0.

부르는 쪽(``foms/web/production/home.py``)이 그날 만들 것 주문의 표시 줄을 한 번 읽어 넘긴다(파트 계정은 판이 읽은 줄을
다시 쓴다). 칸 하나의 값:

* 완료(카드) = 마지막으로 완료한 사람 + "외 n"(다른 완료한 사람 수 — 같이 작업한 사람도 센다). 완료(손 체크 · 카드 안 쓴 파트) =
  체크한 사람.
* 하는 중 · 작업 중 = 작업하는 사람 중 시작한 때 이른 사람 + "외 n"(같이 작업하는 사람도 센다 — "이시영 외 2", 2026-11-25
  multi-holder §8-2 29). 담당이 바뀐 장이 있으면 바꿔 맡은 사람 + "바뀜"("외 n" 대신). 밤을 넘긴 담당은 ``old``(호박 글자 —
  "어제부터" 글은 ``aria`` · 마우스 글에만). 숨은 글 · 마우스 글은 "김재단 작업 중"(§8-2 23 — "담당 미정"은 그대로).
* 담당 없음 = "미정". 카드를 쓴 파트가 아직 미완료면 칸 이름이 "재단 3/5", 그 파트가 첫 미완 공정이면 단계 칸 둘째 줄
  "2장 미완료"(``row['part_miss']``).

``aria`` 는 태블릿 글(시각 없음 — 칸 아래 이름은 태블릿에서 시각을 안 보인다), ``tip`` 은 PC 마우스 글(시각 포함). 카드를 안 쓴
파트의 PC 마우스 글은 지금 글 그대로 두므로 ``tip`` 이 None 이다(:mod:`foms.services.production.pc_view` 가 지금 글을 쓴다).
"""

from __future__ import annotations

import datetime
from typing import Any, Iterable, Optional

from foms.services.datetime_kst import format_datetime_kst
from foms.services.production import mark_crew as mc
from foms.services.production.lang import KO, inner, t
from foms.services.production.part_constants import MARK_STATE_NEED, PRODUCTION_PART_LABELS
from foms.services.production.part_progress import marks_by_part, part_progress, sheet_keys

#: 칸 아래 이름이 없을 때(담당 없음) — 결정표 '미정'(답 ③).
HOLDER_NONE = "미정"


def kst_day(value: Optional[datetime.datetime]) -> Optional[datetime.date]:
    """DB UTC naive 시각 → KST 날짜(없으면 None)."""
    text = format_datetime_kst(value, "%Y-%m-%d") if value is not None else None
    return datetime.date.fromisoformat(text) if text else None


def since_text(picked_at: Optional[datetime.datetime], today: datetime.date, lang: str = KO) -> str:
    """밤 넘긴 담당 글 — 오늘 맡음 = 빈 글, 어제 = "어제부터", 그 전 = "11/20부터"(결정표 다). ``lang`` = 글 언어."""
    day = kst_day(picked_at)
    if day is None or day >= today:
        return ""
    if day == today - datetime.timedelta(days=1):
        return t("어제부터", lang)
    return t("{md}부터", lang, md=f"{day.month}/{day.day}")


def handed_text(from_name: Optional[str], at: Optional[datetime.datetime], today: datetime.date, *,
                with_time: bool = True, lang: str = KO) -> str:
    """담당 바꾸기 요약 — "박엣지에서 바뀜 14:20"(오늘) · "박엣지에서 바뀜 · 어제" · "박엣지에서 바뀜 · 11/20".

    Args:
        from_name: 바꾸기 전 담당 이름(없으면 빈 글을 돌려준다).
        at: 바꾼 때(UTC naive).
        today: KST 오늘.
        with_time: 오늘 바뀐 것에 시각을 붙일지(태블릿 칸 아래 글은 시각을 안 붙인다).
        lang: 글 언어(이름은 적힌 그대로).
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
    """완료한 사람 이름 — 늦게 완료한 차례(같이 작업한 줄은 사람마다, 사람 없는 완료는 줄의 완료한 사람)."""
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
    """완료 칸 — 카드로 완료면 마지막 완료한 사람 + 외 n, 손 체크면 체크한 사람."""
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
    """하는 중 줄들의 작업하는 사람(시작한 때, 이름) — 시작한 때 이른 차례(같이 작업하는 사람도 사람마다)."""
    people: list[tuple[Optional[datetime.datetime], str]] = []
    for row in held:
        crew = mc.crew_of(row)
        pairs = [(mc.from_iso(m.get("at")), str(m.get("name") or "").strip()) for m in crew]
        people += pairs or [(getattr(row, "picked_at", None), str(getattr(row, "picked_by_name", None) or "").strip())]
    return sorted(people, key=lambda pair: (pair[0] is None, pair[0] or datetime.datetime.min))


def _held_cell(held: list[Any], today: datetime.date, lang: str = KO) -> dict[str, Any]:
    """하는 중 칸 — 담당(시작한 때 이른 사람, 담당이 바뀐 장이 있으면 바꿔 맡은 사람) · 외 n · 바뀜 · 밤 넘김."""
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
    """공정 칸 하나 아래 이름.

    Args:
        sd: 주문 ``structured_data``.
        marks: 그 주문 표시 줄들(네 파트).
        part: 파트(= 공정 칸) key.
        step: 첫 화면 공정 칸(``home_steps`` 하나 — ``by`` 가 손 체크한 사람).
        today: KST 오늘.
        lang: 칸 글 언어(이름은 적힌 그대로 — 영어 계정 태블릿 날짜 줄, 설계서 2026-12-03 §4-3). PC 마우스 글 ``tip`` 은 늘 한글.
        keys: 날짜 나눔 줄이면 그 날 몫 도면 열쇠 — "재단 3/5" · 칸 아래 이름을 그 장만으로 센다(없으면 주문 전체).

    Returns:
        ``{kind: done|held|none, name, tail, old, label, aria, tip, progress}`` — ``label`` 은 칸 이름("재단" · "재단 3/5"),
        ``tip`` 은 카드를 쓴 파트의 PC 마우스 글(그 밖은 None).
    """
    label = t(PRODUCTION_PART_LABELS[part], lang)
    progress = part_progress(sd, marks, part, keys=keys)
    only = set(keys) if keys is not None else None
    keys = [k for k in sheet_keys(sd, marks) if only is None or k in only]  # 도면 0장 + 주문 카드 줄 = ['@order'](작업 중 · 완료한 사람 이름이 그 한 장에서)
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
    """PC 마우스 글 — 카드를 쓴 파트가 아직 미완료일 때만 새 글("재단 3/5 · 2장 미완료 · 김재단 작업 중"). 그 밖은 지금 글."""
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
    """단계 칸 둘째 줄 — 지금 공정("재단 중")이 카드를 쓴 파트이고 미완료 장이 있으면 "2장 미완료", 아니면 빈 글."""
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
    """단계 큰 글 대신 쓸 글 — 지금 공정("조립 작업 중")에 담당이 아무도 없으면 "조립 미정", 아니면 빈 글(큰 글 그대로).

    UI 평가 B2(사장님 2026-11-28 "담당 없으면 '조립 미정'"): '작업 중' 은 그 공정 차례라는 뜻이라 아무도 안 잡은 공정을 하는 중으로 읽혔다.
    담당 판정은 칸 아래 이름(:func:`part_holder` ``kind == 'none'`` — "조립 미정")과 같다. 날짜 줄 · PC 상태 칸이 같은 값을 쓴다(``r.stage_none``).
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
    """행마다 ``part_holders``(공정 칸 넷과 같은 순서) · ``part_miss`` · ``stage_none`` 을 단다 — 생산 단계 줄만(쿼리 0).

    Args:
        rows: 첫 화면 행들(``home_steps`` · ``structured_data`` · ``home_stage``).
        marks_by_order: 주문 → 표시 줄(:func:`foms.services.production.part_marks_query.marks_by_order` 꼴).
        today: KST 오늘.
        lang: 칸 글 언어(영어 계정 날짜 화면만 ``'en'`` — ``lang_date`` 가 그릴 장 줄에 다시 부른다).
    """
    for row in rows:
        if row.get("home_view") != "prod" or not row.get("home_steps"):
            continue
        sd = row.get("structured_data") or {}
        marks = list(marks_by_order.get(int(row["id"]), []))
        group = row.get("date_group")  # 날짜 나눔 줄 사본(date_panes.apply_group) — 그 날 몫 도면만 센다
        keys = list(group["keys"]) if group and group.get("keys") else None
        holders = [part_holder(sd, marks, step["key"], step, today, lang, keys) for step in row["home_steps"]]
        row["part_holders"] = holders
        row["part_miss"] = stage_miss(row, holders, lang)
        row["stage_none"] = stage_none(row, holders, lang)


__all__ = ["HOLDER_NONE", "attach_part_holders", "handed_text", "kst_day", "part_holder", "since_text", "stage_miss",
           "stage_none"]
