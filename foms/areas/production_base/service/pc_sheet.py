"""PC 도면 목록 창(한 주문 · 한 공정)에 보일 줄과 단추 자료를 만든다."""

from __future__ import annotations

import datetime
from typing import Any, Optional

from foms.areas.production_base.service import mark_crew as mc
from foms.areas.production_base.service.factory_constants import (
    FACTORIES,
    factory_label,
)
from foms.areas.production_base.service.item_cancel_tag import cancelled_drawing_keys
from foms.areas.production_base.service.part_board import (
    card_item_parts,
    card_item_text,
    is_part_thumb_image,
)
from foms.areas.production_base.service.part_card_state import (
    hand_cell,
    inspect_block,
    order_block,
)
from foms.areas.production_base.service.part_color import card_color
from foms.areas.production_base.service.part_constants import (
    PART_INSPECT,
    PRODUCTION_PART_LABELS,
    VIEW_ONLY_PARTS,
)
from foms.areas.production_base.service.part_holders import HOLDER_NONE
from foms.areas.production_base.service.part_mark_gates import PART_USES_CARDS_MESSAGE
from foms.areas.production_base.service.part_mark_notes import state_words
from foms.areas.production_base.service.part_mark_rules import MarkSnapshot
from foms.areas.production_base.service.part_progress import (
    marks_by_part,
    part_progress,
    per_sheet_only,
)
from foms.areas.production_base.service.production_dashboard_display import (
    _production_first_item,
    _production_material,
    _production_product_label,
    _production_spec_display,
)
from foms.services.datetime_kst import md_hm, parse_datetime_utc
from foms.services.drawing_confirm_cleanup import resolve_final_drawing_files
from foms.services.orders.drawing_factory import has_second_factory, sheet_factory
from foms.services.orders.drawing_fix import blocked

#: 줄 단추. 미완료 도면을 완료로 처리하거나 완료한 도면을 취소한다.
ACT_CHECK = "check"
ACT_UNCHECK = "uncheck"

#: 첫 도면을 완료하면 제작 시작도 함께 되는 주문의 안내. 태블릿 확인 창(``foms-production-parts-modal.js`` 의 firstLine)과 같은 글이다.
START_NOTE = "이 주문 첫 도면이라 제작 시작도 같이 돼요."

#: [완료 취소]가 시작까지 취소하는 시간. 시작하고 이 안에 완료했으면 PC [완료 처리] 한 번으로 둘 다 한 것으로 본다.
UNDO_RELEASE_WINDOW = datetime.timedelta(minutes=2)


def stamp(value: Any) -> str:
    """DB 시각(UTC)을 한국 시각 'M/D HH:MM' 으로 바꾼다. 없거나 못 읽으면 빈 글."""
    return md_hm(value)


def _who(head: str, name: Optional[str], at: Any) -> str:
    """"시작 (이름) · 11/24 08:16" 꼴의 글. 시각이 없으면 이름까지만."""
    text = f"{head} {(name or '').strip() or '-'}"
    when = stamp(at)
    return f"{text} · {when}" if when else text


def state_word(part: str, state: str, hand: Optional[dict[str, Any]], crew: Any = ()) -> str:
    """상태 칸 글. "재단 완료 · (체크한 사람)" · "작업 중" · "재단 1/2 완료" · "기본" · "미정" 등이고 낱말은 감사 글과 같은 함수로 만든다."""
    if hand:
        return str(hand["text"])
    if state in ("need", "done", "basic"):
        return state_words(part, state.upper(), crew).replace("작업 필요", "작업 중")  # 감사 글은 '작업 필요', 화면은 '작업 중'
    return "미정"  # 아직 손대지 않은 도면


def pending_note(state: str, crew: Any) -> Optional[str]:
    """상태 칸 아래 작은 글. 같이 작업하는 도면에서 아직 완료 안 한 사람을 모두 적는다."""
    crew = list(crew)
    left = mc.names(m for m in crew if not mc.is_done(m))
    if state != "need" or not left or len(left) == len(crew):
        return None
    return f"{' · '.join(left)} 작업 중"


def _fallback_row(sd: dict[str, Any]) -> dict[str, str]:
    """도면과 품목을 못 이을 때 쓰는 큰 줄 글과 색. 첫 화면 행과 같은 함수로 만든다."""
    first, items = _production_first_item(sd, drawn_only=True)
    return {"v3_product_label": _production_product_label(items), "v3_spec_display": _production_spec_display(first),
            "v3_material": _production_material(first)}


def _people(crew: Any) -> list[str]:
    """사람마다 시작 · 완료 글을 시작한 차례로 준다."""
    out: list[str] = []
    for item in crew:
        out.append(_who("시작", item.get("name"), item.get("at")))
        if mc.is_done(item):
            out.append(_who("완료", item.get("done_name"), item.get("done_at")))
    return out


def _lines(state: str, snap: MarkSnapshot, row: Any, hand: Optional[dict[str, Any]], step_at: Any) -> dict[str, Any]:
    """줄에 적을 사람별 글과 바뀐 기록. 사람 목록이 없는 줄은 "담당 미정" 이나 "완료 …" 다."""
    if state == "hand":
        lines = [_who("완료", hand.get("name") if hand else None, step_at)]
    elif state == "none":
        lines = [f"담당 {HOLDER_NONE}"]
    elif snap.crew:
        lines = _people(snap.crew)
    elif state in ("done", "basic"):
        lines = [_who("완료", snap.done_by_name, getattr(row, "done_at", None))]
    else:
        lines = []
    handed = None
    if snap.handed_from_name and state != "hand":
        when = stamp(snap.handed_at)
        handed = f"{snap.handed_from_name}에서 바뀜" + (f" {when}" if when else "")
    return {"lines": lines, "handed": handed}


def undo_releases(state: str, snap: MarkSnapshot, viewer_id: Any) -> bool:
    """[완료 취소] 뒤에 시작까지 취소할지. 보는 사람 혼자 작업했고 스스로 :data:`UNDO_RELEASE_WINDOW` 안에 완료했을 때만 그렇다.

    같이 작업한 도면, 남이 시작한 도면, 대신 완료한 도면은 완료만 취소한다.
    """
    crew = snap.crew
    if state != "done" or viewer_id is None or len(crew) != 1:
        return False
    item = crew[0]
    if item.get("uid") != viewer_id or item.get("done_uid") != viewer_id:
        return False
    picked, done = parse_datetime_utc(item.get("at")), parse_datetime_utc(item.get("done_at"))
    return picked is not None and done is not None and datetime.timedelta(0) <= done - picked <= UNDO_RELEASE_WINDOW


def sheet_row(sd: dict[str, Any], entry: dict[str, Any], no: int, of: int, ctx: dict[str, Any]) -> dict[str, Any]:
    """도면 한 장의 줄 자료를 만든다. ``no`` 는 1부터 센 번호, ``of`` 는 전체 수다.

    ``ctx`` 는 ``{part, rows(그 공정의 표시 줄), marks(네 공정), hand, order_block(주문 전체 막힘), block_row, fix(도면별 막힘),
    step_at, fallback, viewer_id}``.

    Returns:
        ``{key, no, of, label, item, image, filename, view_url, state, word, note, lines, handed, block, act,
        seen,
        undo_releases}``. 엣지 창에는 태블릿 카드와 같은 ``color`` 가 더 있다. ``block`` 은 막힌 까닭 ``{kind, text, why}`` 이고 막힌
        미완료
        도면은 ``act`` 가 None 이라 단추가 없다. ``seen`` 은 화면이 본 상태로, 단추를 누르면 그대로 보낸다.
    """
    part, key = ctx["part"], entry["key"]
    row = ctx["rows"].get(key)
    snap = MarkSnapshot.from_row(row)
    hand = ctx["hand"]
    state = "hand" if hand else snap.seen_key
    block = None
    if state in ("none", "need"):  # 도면별 막힘은 그 도면만 막는다
        block = (ctx["order_block"] or order_block(ctx["block_row"], entry, fix=ctx["fix"])
                 or (inspect_block(sd, ctx["marks"], key) if part == PART_INSPECT else None))
    name, spec = card_item_text(sd, entry, ctx["fallback"])
    color = card_color(sd, entry, card_item_parts(sd, entry, ctx["fallback"])[2], part)  # 색은 재단 · 엣지에만 있다
    act = None if state == "hand" or block else (ACT_UNCHECK if state in ("done", "basic") else ACT_CHECK)
    return {
        "key": key, "no": no, "of": of, "label": f"도면 {no}/{of}",
        "item": f"{name or '품목 없음'}{f' · {spec}' if spec else ''}",
        "image": is_part_thumb_image(entry), "filename": entry.get("filename") or "", "view_url": entry.get("view_url") or "",
        "state": state, "word": state_word(part, state, hand, snap.crew),
        "note": "작업 시트에서 완료" if state == "hand" else pending_note(state, snap.crew),
        **_lines(state, snap, row, hand, ctx["step_at"]),
        "block": {k: block[k] for k in ("kind", "text", "why")} if block else None,
        "act": act, "seen": snap.seen_key, "undo_releases": undo_releases(state, snap, ctx["viewer_id"]),
        **({"color": color} if color else {}),  # 엣지 색 이름표
    }


def _step_at(sd: dict[str, Any], part: str) -> Any:
    production = sd.get("production") if isinstance(sd.get("production"), dict) else {}
    for step in production.get("steps") if isinstance(production.get("steps"), list) else []:
        if isinstance(step, dict) and step.get("key") == part:
            return step.get("at")
    return None


def _factory_rows(sd: dict[str, Any], entries: list[dict[str, Any]], rows: list[dict[str, Any]],
                  writable: tuple[int, ...]) -> None:
    """두 공장이 섞인 주문이면 줄마다 공장을 적고, 보는 사람이 쓸 수 없는 공장의 줄은 단추를 뺀다.

    PC 는 감독용이라 두 공장 줄을 모두 자세히 보인다. 2공장 도면이 없고 모두 쓸 수 있으면 아무 칸도 더하지 않는다.
    """
    mixed = has_second_factory(sd)
    for row, entry in zip(rows, entries):
        factory = sheet_factory(sd, entry)
        if mixed:
            row["factory"], row["factory_label"] = factory, factory_label(factory)
        if factory not in writable:
            row["act"], row["other_factory"] = None, True


def build_part_sheet(sd: Any, marks: list[Any], part: str, *, hold_active: bool, viewer_id: Any = None,
                     writable: tuple[int, ...] = FACTORIES, lead: bool = False) -> dict[str, Any]:
    """한 주문 · 한 공정의 도면 목록 창 자료를 만든다.

    Args:
        marks: 그 주문의 표시 줄 전부. 검수 순서를 보려면 네 공정이 모두 있어야 한다.
        hold_active: 보류 중인지.
        viewer_id: 보는 사람 id. 없으면 ``undo_releases`` 는 늘 거짓이다.
        writable: 보는 사람이 쓸 수 있는 공장.
        lead: 보는 사람이 보류를 풀 수 있는지(보류 글만 가른다).

    Returns:
        ``{part, label, total, done_n, uses_cards, notice, all, hand_off, hand, rows, keys, cancel_keys}``.
        ``notice`` 는 남은 도면
        안내, ``cancel_keys`` 는 품목 취소로 빠진 도면, ``all`` 은 [모두 완료 처리]를 보일지(도면이 있으면 늘 거짓), ``hand_off`` 는 손으로
        켠 공정 칸을 [모두 완료 취소]로 끌 수 있는지다.
    """
    sd = sd if isinstance(sd, dict) else {}
    entries = resolve_final_drawing_files(sd)
    progress = part_progress(sd, marks, part)
    hand = hand_cell(sd, marks, part)
    left = len(progress["left_keys"])
    block_row = {"hold_active": hold_active, "structured_data": sd}
    ctx = {"part": part, "rows": marks_by_part(marks).get(part, {}), "marks": marks, "hand": hand,
           "order_block": order_block(block_row, lead=lead), "block_row": block_row, "fix": blocked(sd),
           "step_at": _step_at(sd, part), "fallback": _fallback_row(sd), "viewer_id": viewer_id}
    rows = [sheet_row(sd, entry, i + 1, len(entries), ctx) for i, entry in enumerate(entries)]
    _factory_rows(sd, entries, rows, writable)
    view_only = part in VIEW_ONLY_PARTS  # 보기만 하는 공정은 단추가 없고 쓰기 API 도 403 이다
    if view_only:
        for row in rows:
            row["act"] = None
    return {
        "part": part, "label": PRODUCTION_PART_LABELS[part], "total": len(entries), "done_n": progress["done_n"],
        "uses_cards": progress["uses_cards"],
        "notice": PART_USES_CARDS_MESSAGE.format(left=left) if progress["uses_cards"] and entries and left else None,
        # 서버가 막는 것(보류 · 도면 고치는 중 · 도면이 있는 주문의 공정 칸 켜기)은 단추도 보이지 않는다. 끄기(hand_off)는 언제나 된다.
        "all": bool(entries) and not progress["uses_cards"] and not progress["done"] and not ctx["order_block"]
        and not per_sheet_only(sd) and not view_only,
        "hand_off": bool(hand) and not view_only, "hand": hand["text"] if hand else None,
        "rows": rows, "keys": [entry["key"] for entry in entries], "cancel_keys": cancelled_drawing_keys(sd),
    }
