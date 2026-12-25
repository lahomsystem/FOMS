"""part_card_crew.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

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

#: 받침으로 읽는 숫자(영 · 일 · 삼 · 육 · 칠 · 팔) — "외 1과" · "외 2와".
_FINAL_DIGITS = "013678"


def _has_final(name: str) -> bool:
    """마지막 글자에 받침이 있는지(한글 · 숫자 — 그 밖은 받침 있음으로 본다)."""
    last = name[-1]
    if "가" <= last <= "힣":
        return (ord(last) - ord("가")) % 28 != 0
    return last in _FINAL_DIGITS if last.isdigit() else True


def with_particle(name: str) -> str:
    """이름 + 과/와 — "이시영과" · "이시영 · 김재단 외 2와"(빈 이름은 빈 글)."""
    name = (name or "").strip()
    return f"{name}{'과' if _has_final(name) else '와'}" if name else ""


def _line(people: Iterable[Any]) -> str:
    return mc.name_line(str(p or "").strip() for p in people)


def _sentence(people: Iterable[Any]) -> str:
    """문장 속 이름 줄("외 n명" — Q20) = :func:`~foms.services.production.mark_crew.name_sentence` 한 벌(칸 글은 :func:`_line`)."""
    return mc.name_sentence(str(p or "").strip() for p in people)


def _subject(people: Iterable[Any]) -> str:
    """문장 속 이름 줄 + 이/가("이시영 · 김재단 외 2명이")."""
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
    """고르기 창 한 사람 — 이름 · 완료 · 시작한 때 + 그 사람을 나로 바꾼 줄(``swap``) · 그 사람을 뺀 줄(``drop``)."""
    uid = item.get("user_id")
    swapped = [viewer_name if h.get("user_id") == uid else h.get("name") for h in rows]
    return {"uid": uid, "name": item.get("name") or "", "subj": subject_particle(str(item.get("name") or "")),
            "done": bool(item.get("done")), "at": item.get("picked_at"),
            "day": item.get("picked_day"), "swap": _line(swapped) if uid != viewer_id else "",
            "drop": _line(h.get("name") for h in rows if h.get("user_id") != uid)}


def crew_view(holders: Optional[list[dict[str, Any]]], viewer_id: Any, viewer_name: Optional[str],
              basic_name: Optional[str] = None) -> dict[str, Any]:
    """보는 사람 한 명이 카드 · 창에 그릴 글 전부(이름 줄은 모두 :func:`~mark_crew.name_line`).

    Args:
        holders: 응답 꼴 목록(:func:`~foms.services.production.part_mark_rules.holder_rows` — ``user_id`` · ``name`` · ``done`` ·
            ``picked_at`` · ``picked_day`` · ``done_name``).
        basic_name: 이 장에 [기본]을 누른 사람 — 작업과 같이 남아 있을 때(재단, 2026-12-23).
        viewer_id · viewer_name: 보는 사람(같이 작업 창 "→ 이시영 · 김재단 작업 중" · 담당 바꾸기 줄에 들어갈 이름).

    Returns:
        ``{basic, n, d, me, who, head, left, others_left, done, with, tag, join, who_subj, done_subj, others_left_subj, at, day, sig,
        once, people}`` — ``me`` = 내 몫(none · held · done), ``who`` = 모두, ``head`` = 칸 글("이시영 · 김재단 외 1 작업 중" — "외 n" ·
        "작업 중"은 안 쪼개짐), ``left`` = 아직인 사람, ``others_left`` = 나 빼고 아직인 사람, ``done`` = 완료한 사람(대신 완료면 반장),
        ``with`` = 나 빼고 모두, ``tag`` = 내 작업 꼬리 문장("이시영과 같이" · "이시영 · 최재단 외 1명과 같이" · 남이 완료했으면
        "이시영 완료") + " · 기본 최재단", ``basic`` = 기본 누른 사람 이름(없으면 빈 글), ``join`` = 나를 더한 줄(지금 줄 + " · 나" — 내 이름은 "외 n" 에 안 숨는다), ``*_subj`` = 문장 속 이름 줄 + 이/가("이시영 · 김재단 외 2명이" — 창 안내 글),
        ``at`` · ``day`` = 첫 사람이 시작한 때, ``sig`` = 받아 오기 견줌 표지("31:1,44:0"), ``once`` = 바로 완료한 도면(한 사람이
        시작과 완료를 한 요청에서 — [완료 취소] 한 번에 미정, 11-27), ``people`` = 사람마다(:func:`_person`).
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
        # 같이 작업 창 "→ … 작업 중" — 지금 줄 뒤에 새로 들어오는 사람(보는 사람)을 이름으로 붙인다("김재단 · 오재단 · 박반장" ·
        # "이시영 · 김재단 외 1 · 박재단"). "외 n" 에 숨으면 누가 더해지는지 안 보였다(시뮬 다듬기 2026-11-29)
        "join": (f"{who} · {viewer_name}" if who else viewer_name) if me == mc.SHARE_NONE and viewer_name else who,
        "at": first.get("picked_at"), "day": first.get("picked_day"),
        "sig": ",".join(f"{h.get('user_id')}:{1 if h.get('done') else 0}" for h in rows),
        "once": len(rows) == 1 and bool(rows[0].get("once")),  # 바로 완료한 도면(mark_crew.done_at_once) — [완료 취소] 창 줄 "→ 미정"
        "people": [_person(rows, h, viewer_id, viewer_name) for h in rows],
    }


def attach_crew(mark: Any, viewer: Any) -> Any:
    """응답 · 받아 오기 표시 한 장에 보는 사람 몫 칸 ``crew`` 를 붙인다(같은 dict 를 고쳐 돌려준다 — 표시가 아니면 그대로)."""
    if isinstance(mark, dict) and isinstance(mark.get("holders"), list):
        mark["crew"] = crew_view(mark["holders"], getattr(viewer, "id", None), actor_name(viewer),
                                 mark.get("basic_by_name"))
    return mark


def card_crew(snap: MarkSnapshot, state: str, ctx: dict[str, Any]) -> dict[str, Any]:
    """카드 한 장의 내 몫 · 칸 소속 · 배지(판 :func:`~foms.services.production.part_board.build_card` 가 부른다).

    Args:
        snap: 그 장 · 그 파트 표시 모습(목록 포함).
        state: 카드 상태(none · need · basic · done · hand — 손 체크 포함).
        ctx: 판 맥락(``user_id`` · ``viewer_name`` · ``mine`` — 파트 계정인지).

    Returns:
        ``{crew, picked_by_me, done_by_me, taken_by_other, badge, in_need, in_done}`` — ``crew`` = :func:`crew_view`(사람이
        없으면 None), ``picked_by_me`` = 내 몫이 작업 중, ``done_by_me`` = 내 몫 완료(사람 없는 완료 · 기본은 끝낸 사람이 나).
    """
    me, mine = ctx["user_id"], ctx["mine"]
    rows = holder_rows(snap.crew)
    view = crew_view(rows, me, ctx.get("viewer_name"), (snap.basic or {}).get("name")) if rows else None
    share = view["me"] if view else mc.SHARE_NONE
    held = share == mc.SHARE_HELD
    done_by_me = share == mc.SHARE_DONE or (not rows and me is not None and snap.done_by_user_id == me)
    finished = state in ("done", "basic")
    basic_by_me = me is not None and (snap.basic or {}).get("uid") == me  # 내가 [기본]을 누른 장은 남이 완료해도 내 '완료' 칸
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
