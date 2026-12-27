"""도면을 함께 작업하는 사람을 카드와 창에 쓸 글로 만든다."""

from __future__ import annotations

from typing import Any, Iterable, Optional

from foms.areas.production_base.service import mark_crew as mc
from foms.areas.production_base.service.part_mark_notes import actor_name
from foms.areas.production_base.service.part_mark_rules import (
    MarkSnapshot,
    holder_rows,
    subject_particle,
)

NBSP = " "

#: 읽을 때 받침이 있는 숫자(영 · 일 · 삼 · 육 · 칠 · 팔). "외 1과" · "외 2와"를 가른다.
_FINAL_DIGITS = "013678"


def _has_final(name: str) -> bool:
    """마지막 글자에 받침이 있는지. 한글도 숫자도 아니면 있다고 본다."""
    last = name[-1]
    if "가" <= last <= "힣":
        return (ord(last) - ord("가")) % 28 != 0
    return last in _FINAL_DIGITS if last.isdigit() else True


def with_particle(name: str) -> str:
    """이름에 과/와를 붙인다(빈 이름은 빈 글)."""
    name = (name or "").strip()
    return f"{name}{'과' if _has_final(name) else '와'}" if name else ""


def _line(people: Iterable[Any]) -> str:
    return mc.name_line(str(p or "").strip() for p in people)


def _sentence(people: Iterable[Any]) -> str:
    """문장 속에 쓰는 이름 줄. 칸에 쓰는 글은 :func:`_line` 이다."""
    return mc.name_sentence(str(p or "").strip() for p in people)


def _subject(people: Iterable[Any]) -> str:
    """문장 속 이름 줄에 이/가를 붙인다."""
    return subject_particle(_sentence(people))


def _names(rows: list[dict[str, Any]]) -> list[str]:
    return [str(h.get("name") or "").strip() for h in rows]


def _done_names(rows: list[dict[str, Any]]) -> list[str]:
    out: list[str] = []
    for h in rows:
        name = str(h.get("done_name") or "").strip() if h.get("done") else ""
        if name and name not in out:
            out.append(name)
    return out


def _share(rows: list[dict[str, Any]], viewer_id: Any) -> str:
    me = next((h for h in rows if viewer_id is not None and h.get("user_id") == viewer_id), None)
    if me is None:
        return mc.SHARE_NONE
    return mc.SHARE_DONE if me.get("done") else mc.SHARE_HELD


def _person(rows: list[dict[str, Any]], item: dict[str, Any], viewer_id: Any, viewer_name: str) -> dict[str, Any]:
    """고르기 창의 한 사람. ``swap`` 은 그 사람을 나로 바꾼 뒤의 이름 줄, ``drop`` 은 그 사람을 뺀 뒤의 이름 줄이다."""
    uid = item.get("user_id")
    swapped = [viewer_name if h.get("user_id") == uid else h.get("name") for h in rows]
    return {"uid": uid, "name": item.get("name") or "", "subj": subject_particle(str(item.get("name") or "")),
            "done": bool(item.get("done")), "at": item.get("picked_at"),
            "day": item.get("picked_day"), "swap": _line(swapped) if uid != viewer_id else "",
            "drop": _line(h.get("name") for h in rows if h.get("user_id") != uid)}


def crew_view(holders: Optional[list[dict[str, Any]]], viewer_id: Any, viewer_name: Optional[str],
              basic_name: Optional[str] = None) -> dict[str, Any]:
    """보는 사람에게 맞춰 카드와 창에 쓸 글을 모두 만든다. ``holders`` 는 ``part_mark_rules.holder_rows`` 의 목록이다.

    ``me`` = 내 몫(none · held · done), ``who`` = 모두, ``head`` = 칸 글, ``left`` = 아직인 사람, ``others_left`` = 나 빼고
    아직인
    사람, ``done`` = 완료한 사람, ``with`` = 나 빼고 모두, ``tag`` = 내 작업 칸 뒤에 붙는 글, ``join`` = 나를 더한 줄,
    ``*_subj`` = 이/가를 붙인 이름 줄, ``at`` · ``day`` = 첫 사람이 시작한 때, ``basic`` = [기본]을 누른 사람.
    ``sig`` 는 받아 오기가 바뀐 것을 알아채는 값, ``once`` 는 시작과 완료를 한 번에 누른 도면인지다.
    """
    rows = [h for h in (holders or []) if isinstance(h, dict)]
    viewer_name = (viewer_name or "").strip()
    me = _share(rows, viewer_id)
    who = _line(_names(rows))
    others = [h for h in rows if h.get("user_id") != viewer_id] if me != mc.SHARE_NONE else rows
    others_done = _done_names(others)
    with_line = _line(h.get("name") for h in others) if me != mc.SHARE_NONE else ""
    with_words = _sentence(h.get("name") for h in others) if me != mc.SHARE_NONE else ""
    others_left = [h.get("name") for h in others if not h.get("done")]
    first = rows[0] if rows else {}
    basic = str(basic_name or "").strip()
    tag = f"{_sentence(others_done)} 완료" if others_done else f"{with_particle(with_words)} 같이" if with_words else ""
    tag = " · ".join(t for t in (tag, f"기본 {basic}" if basic else "") if t)
    return {
        "basic": basic,
        "n": len(rows), "d": sum(1 for h in rows if h.get("done")), "me": me, "who": who,
        "head": f"{who.replace(' 외 ', ' 외' + NBSP)} 작업{NBSP}중" if who else "",
        "left": _line(h.get("name") for h in rows if not h.get("done")),
        "others_left": _line(others_left), "done": _line(_done_names(rows)), "with": with_line,
        "tag": tag if me == mc.SHARE_HELD else "",
        "who_subj": _subject(_names(rows)), "done_subj": _subject(_done_names(rows)), "others_left_subj": _subject(others_left),
        # 새로 들어가는 나를 줄 끝에 이름으로 붙인다. "외 n"에 숨으면 누가 더해지는지 보이지 않는다
        "join": (f"{who} · {viewer_name}" if who else viewer_name) if me == mc.SHARE_NONE and viewer_name else who,
        "at": first.get("picked_at"), "day": first.get("picked_day"),
        "sig": ",".join(f"{h.get('user_id')}:{1 if h.get('done') else 0}" for h in rows),
        "once": len(rows) == 1 and bool(rows[0].get("once")),  # 이런 도면은 [완료 취소] 한 번에 미정으로 돌아간다
        "people": [_person(rows, h, viewer_id, viewer_name) for h in rows],
    }


def attach_crew(mark: Any, viewer: Any) -> Any:
    """응답의 표시 한 장에 보는 사람 몫 칸 ``crew`` 를 붙여 같은 dict 를 돌려준다."""
    if isinstance(mark, dict) and isinstance(mark.get("holders"), list):
        mark["crew"] = crew_view(mark["holders"], getattr(viewer, "id", None), actor_name(viewer),
                                 mark.get("basic_by_name"))
    return mark


def card_crew(snap: MarkSnapshot, state: str, ctx: dict[str, Any]) -> dict[str, Any]:
    """카드 한 장에서 내 몫이 무엇이고 어느 칸에 세는지.

    ``picked_by_me`` 는 내 몫이 작업 중인지, ``done_by_me`` 는 내 몫이 완료인지다. ``crew`` 는 :func:`crew_view` 이고 사람이 없으면 None.
    """
    me, mine = ctx["user_id"], ctx["mine"]
    rows = holder_rows(snap.crew)
    view = crew_view(rows, me, ctx.get("viewer_name"), (snap.basic or {}).get("name")) if rows else None
    share = view["me"] if view else mc.SHARE_NONE
    held = share == mc.SHARE_HELD
    done_by_me = share == mc.SHARE_DONE or (not rows and me is not None and snap.done_by_user_id == me)
    finished = state in ("done", "basic")
    basic_by_me = me is not None and (snap.basic or {}).get("uid") == me  # 내가 [기본]을 누른 도면은 남이 완료해도 내 '완료'로 센다
    badge = None
    if state == "need":
        badge = "taken" if mine and share == mc.SHARE_NONE else "need"
    elif finished:
        badge = state
    return {
        "crew": view, "picked_by_me": held, "done_by_me": done_by_me,
        "taken_by_other": state == "need" and share == mc.SHARE_NONE,
        "badge": badge,
        "in_need": state == "need" and (held or not mine),
        "in_done": (finished and (done_by_me or basic_by_me or not mine)) or (state == "hand" and not mine)
        or (state == "need" and share == mc.SHARE_DONE),
    }
