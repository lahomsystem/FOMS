"""날짜마다의 도면 작업판을 만든다. 도면 하나가 카드 하나다."""

from __future__ import annotations

import datetime
from typing import Any, Optional

from foms.areas.production_base.service import mark_crew as mc
from foms.areas.production_base.service.change_tag import (
    card_alerts,
    change_tag,
    restart_tag,
)
from foms.areas.production_base.service.date_groups import group_files, row_finish
from foms.areas.production_base.service.drawing_notes_read import card_note
from foms.areas.production_base.service.factory_scope import (
    elsewhere_head,
    elsewhere_info,
    other_factories,
)
from foms.areas.production_base.service.item_cancel_tag import drop_cancel_lines
from foms.areas.production_base.service.order_card import is_order_entry
from foms.areas.production_base.service.part_access import (
    VIEW_ADMIN,
    VIEW_NONE,
    VIEW_PART,
    part_account_parts,
    part_view_mode,
)
from foms.areas.production_base.service.part_board_ctx import (
    MarkIndex,
    SheetIndex,
    board_ctx,
)
from foms.areas.production_base.service.part_card_crew import card_crew
from foms.areas.production_base.service.part_card_state import (
    FINISHED_STATES,
    away_slots,
    claim_notes,
    goes_to_mine_tab,
    inspect_block,
    order_block,
    sort_rank,
)
from foms.areas.production_base.service.part_color import (
    card_color,
    color_rank,
    color_runs,
)
from foms.areas.production_base.service.part_color import (
    linked_items as _linked_items,
)
from foms.areas.production_base.service.part_constants import (
    BASIC_ALLOWED_PARTS,
    MARK_STATE_NONE,
    PART_CUT,
    PART_INSPECT,
    PRODUCTION_PART_KEYS,
    PRODUCTION_PART_LABELS,
    VIEW_ONLY_PARTS,
    WORK_PART_KEYS,
    basic_view,
    basic_word,
)
from foms.areas.production_base.service.part_mark_rules import (
    MarkSnapshot,
    mark_payload,
)
from foms.areas.production_base.service.production_dashboard_display import (
    production_material,
    production_spec_display,
)
from foms.areas.production_base.service.restart_card import STOP_WORD
from foms.areas.production_base.service.steps import (
    REWORK_KEYS,
    REWORK_STEPS,
    rework_pick,
)
from foms.core.clock import now_utc_naive
from foms.services.order_hold.work import drawing_hold
from foms.services.orders.drawing_factory import sheet_factory
from foms.services.orders.drawing_fix import file_successor
from foms.services.orders.drawing_fix_requests import can_request_people
from foms.services.orders.item_no_drawing import drop_no_drawing

#: 날짜 하나에 그리는 카드 상한. 넘친 수는 ``hidden`` 으로 알린다.
PART_BOARD_CARD_CAP = 200

#: 작은 그림을 만들 수 있는 확장자. 작은 그림 주소(``part_thumb.py``)와 카드가 함께 쓴다. PDF 같은 나머지는 파일 표로 보인다.
PART_THUMB_IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp")

#: 30초 받아 오기에서 서버 시각을 되감는 초. 표시 줄의 ``updated_at`` 은 commit 전에 찍히므로, 되감지 않으면 그 사이에 받아 간
#: 화면이 그 줄을 영영 놓친다. 겹쳐 받은 줄은 화면이 상태를 견줘 건너뛴다.
PART_SYNC_OVERLAP_SECONDS = 15

#: 다른 공정 줄의 상태 낱말. 색은 화면이 ``tone`` 으로 고른다. 재단 '기본'과 조립 '없음'은 ``part_constants.basic_word`` 가 준다.
_OTHER_WORDS = {"done": "완료", "need": "작업 중", "none": "미정"}

#: 다른 공정도 내가 맡아 작업 중일 때의 색 이름. 공정을 여럿 맡은 계정에서만 쓴다.
MINE_TONE = "mine"
MINE_WORD = "내 작업"


def other_part_word(part: str, state_key: str, mine: bool = False) -> dict[str, str]:
    """다른 공정 줄의 낱말 하나 ``{part, label, word, tone}``. ``mine`` 이고 작업 중이면 "내 작업"이다."""
    if mine and state_key == "need":
        return {"part": part, "label": PRODUCTION_PART_LABELS[part], "word": MINE_WORD, "tone": MINE_TONE}
    words = {**_OTHER_WORDS, "basic": basic_word(part, short=True)} if part in BASIC_ALLOWED_PARTS else _OTHER_WORDS
    tone = state_key if state_key in words else "none"
    return {"part": part, "label": PRODUCTION_PART_LABELS[part], "word": words[tone], "tone": tone}


def mine_other(row: Any, part: str, viewer_id: Any, viewer_parts: tuple[str, ...]) -> bool:
    """다른 공정 줄에 "내 작업"으로 적을지 — 그 공정이 내가 맡은 공정이고 내 몫이 작업 중인지."""
    return (part in viewer_parts and row is not None and viewer_id is not None
            and mc.share_of(mc.crew_of(row), viewer_id) == mc.SHARE_HELD)


def part_sync_cursor(now: Optional[datetime.datetime] = None) -> str:
    """30초 받아 오기의 다음 ``since``. 서버 시각(UTC naive)에서 :data:`PART_SYNC_OVERLAP_SECONDS` 를 뺀 ISO 글이다.

    기기 시계가 어긋나도 남의 표시를 빠뜨리지 않도록 화면도 이 값을 쓴다.
    """
    base = now or now_utc_naive()
    return (base - datetime.timedelta(seconds=PART_SYNC_OVERLAP_SECONDS)).isoformat(timespec="microseconds")


def is_part_thumb_image(entry: dict[str, Any]) -> bool:
    """작은 그림을 만들 수 있는 도면인지. 저장소 key 의 확장자로 보고, 없으면 파일 이름으로 본다."""
    for name in (entry.get("key"), entry.get("filename")):
        text = str(name or "").strip().lower()
        if "." in text.rsplit("/", 1)[-1]:
            return text.endswith(PART_THUMB_IMAGE_EXTS)
    return False


def card_item_parts(sd: dict[str, Any], entry: dict[str, Any], row: dict[str, Any]) -> tuple[str, str, str]:
    """카드에 쓸 ``(품목 이름, 치수, 색)``. 도면에 이어진 품목의 이름들과 첫 품목의 치수 · 색이다.

    품목과 이어지지 않은 도면은 이름만 준다. 첫 품목의 치수와 색을 다른 품목 도면에 붙이면 잘못 만들 수 있어서다. 주문의 품목이
    하나뿐이거나 도면 없는 주문 카드면 헷갈릴 일이 없어 그대로 쓴다. 색은 날짜 줄 · 작업 시트와 같은 규칙(``production_material``)이다.
    """
    linked, names = _linked_items(sd, entry)
    if names:
        return ", ".join(names), production_spec_display(linked[0]), production_material(linked[0])
    label = str(row.get("v3_product_label") or "")
    items = sd.get("items") if isinstance(sd.get("items"), list) else []
    if is_order_entry(entry) or sum(1 for it in drop_no_drawing(items) if isinstance(it, dict)) == 1:  # "도면 없음" 품목은 세지 않는다
        return label, str(row.get("v3_spec_display") or ""), str(row.get("v3_material") or "")
    return label, "", ""


def card_item_text(sd: dict[str, Any], entry: dict[str, Any], row: dict[str, Any]) -> tuple[str, str]:
    """PC 도면 목록 창의 ``(품목 이름, 치수)``. 품목과 이어지지 않은 도면에도 첫 품목 치수를 쓰는 점이 카드와 다르다."""
    linked, names = _linked_items(sd, entry)
    if names:
        return ", ".join(names), production_spec_display(linked[0])
    return str(row.get("v3_product_label") or ""), str(row.get("v3_spec_display") or "")


def _prev_name(snap: MarkSnapshot) -> str:
    """옛 도면 줄의 이름 글. 완료면 완료한 사람, 아니면 작업하는 사람이다."""
    done = mc.done_names(snap.crew) if snap.seen_key == "done" else []
    return mc.name_line(done or mc.names(snap.crew)) or (snap.done_by_name or snap.picked_by_name or "").strip()


def _prev_word(row: Any) -> str:
    """옛 도면 표시 한 줄의 낱말(예: '재단 완료(이름)'). 다시 시작으로 닫힌 줄은 끝낸 것이 아니므로 '작업 멈춤(이름)'이다."""
    label = PRODUCTION_PART_LABELS.get(str(row.part), "")
    snap = MarkSnapshot.from_row(row)
    if snap.seen_key == "done":
        word = STOP_WORD if any(mc.is_stopped(m) for m in snap.crew) else f"{label} 완료"
        return f"{word}({_prev_name(snap) or '-'})"
    if snap.seen_key == "basic":
        return f"{basic_word(str(row.part))}({row.done_by_name or '-'})"
    return f"{label} 중({_prev_name(snap) or '-'})"


def replaced_info(order_id: int, entry: dict[str, Any], current_keys: set[str], by_sheet: SheetIndex,
                  part: str, successor: str = "") -> Optional[dict[str, Any]]:
    """바뀐 도면이면 옛 도면의 진행 ``{label, prev:{part:{state, name}}}``, 아니면 None.

    옛 도면은 시트 신원(``sheet_id``)으로 찾고, 직접 올린 파일이면 이어받은 옛 key(``successor``)로 찾는다. ``label`` 은 보고 있는
    공정의 옛 진행이고, 없으면 '바뀐 도면'이다.
    """
    slot = str(entry.get("sheet_id") or "") or (f"file:{successor}" if successor else "")
    if not slot:
        return None
    old = [r for r in by_sheet.get((order_id, slot), []) if str(r.drawing_key) not in current_keys]
    if not old:
        return None
    latest: dict[str, Any] = {}
    # 같은 시각에 쓴 줄이 여럿이면 id 가 큰 줄을 나중으로 본다. 쿼리에 ORDER BY 가 없어 줄 차례를 믿을 수 없다
    for row in sorted(old, key=lambda r: (r.updated_at is not None, r.updated_at, getattr(r, "id", None) or 0)):
        if row.state != MARK_STATE_NONE:
            latest[str(row.part)] = row
    snaps = {key: MarkSnapshot.from_row(r) for key, r in latest.items()}
    prev = {key: {"state": s.seen_key, "name": _prev_name(s) or None} for key, s in snaps.items()}
    mine = latest.get(part)
    word = _prev_word(mine) if mine is not None else ""
    # "옛 도면으로 재단 완료(이름)" · "옛 도면은 기본(이름)" · "옛 도면 작업 멈춤(이름)"
    josa = "은" if mine is not None and snaps[part].seen_key == "basic" else ("" if word.startswith(STOP_WORD) else "으로")
    label = f"옛 도면{josa} {word}" if mine is not None else "바뀐 도면"
    return {"label": label, "prev": prev}


def _other_words(order_id: int, key: str, part: str, marks: MarkIndex, hands: dict[str, Any],
                 ctx: dict[str, Any]) -> list[dict[str, str]]:
    """다른 공정 줄의 낱말들. 공정 칸을 손으로 체크한 공정은 모든 도면을 '완료'로 본다."""
    words = []
    for other in WORK_PART_KEYS:  # 엣지는 보기만 하므로 적지 않는다
        if other == part:
            continue
        row = marks.get((order_id, key, other))
        state = "done" if hands.get(other) else MarkSnapshot.from_row(row).seen_key
        words.append(other_part_word(other, state, mine_other(row, other, ctx["user_id"], ctx["own_parts"])))
    return words


def _card_state(row: dict[str, Any], entry: dict[str, Any], snap: MarkSnapshot, ctx: dict[str, Any]) -> dict[str, Any]:
    """카드의 상태 칸 — 손 체크 · 막힘 · 어제부터 이어진 작업 · 바뀐 기록 · 첫 카드와 작업하는 사람 칸(``card_crew``).

    보류나 주문 전체의 도면 수정은 모든 도면을 막고, 도면 하나만 고치는 중이면 그 도면만 막는다.
    """
    order_id, part, key = int(row["id"]), ctx["part"], entry["key"]
    sd = row.get("structured_data") or {}
    marks = ctx["order_marks"].get(order_id, [])
    hands = ctx["hands"][order_id]
    hand = hands.get(part)
    state = "hand" if hand else snap.seen_key
    crew = card_crew(snap, state, ctx)
    picked_by_me = crew["picked_by_me"]
    # 이미 읽은 주문만 본다
    card_block = ctx["blocks"][order_id] or order_block(row, entry, fix=ctx["fix"][order_id], lead=ctx["lead"])
    block = None
    if state in ("none", "need"):
        block = card_block or (inspect_block(sd, marks, key) if part == PART_INSPECT else None)
    # 막힘은 완료한 카드에도 싣는다. 완료를 되돌린 뒤 스크립트가 그리는 칸이 서버가 그리는 칸과 같아야 한다
    notes = claim_notes(snap, ctx["today"], mine=picked_by_me and ctx["writable"], crew_tag=(crew["crew"] or {}).get("tag", ""))
    mark = mark_payload(snap) if snap.seen_key != "none" else {}
    notes.update(picked_day=mark.get("picked_day"), picked_at=mark.get("picked_at"), handed_from_name=snap.handed_from_name,
                 handed_at=mark.get("handed_at"))
    # 검수 담당의 완료한 검수 카드에 [제작 완료]를 단다(part_board_ctx._finish_offers)
    finish = ctx.get("finish", {}).get(order_id) if part == PART_INSPECT and state == "done" else None
    return {"state": state, "hand": hand, "block": block, "order_block": card_block, **row_finish(row, finish), **crew,
            "mine_row": state == "need" and picked_by_me and ctx["writable"],
            "first_card": not row.get("home_has_run"), "hand_parts": sorted(p for p, h in hands.items() if h), **notes}


def build_card(row: dict[str, Any], entry: dict[str, Any], position: tuple[int, int, int], marks: MarkIndex,
               ctx: dict[str, Any]) -> dict[str, Any]:
    """도면 하나의 카드 자료. ``position`` 은 (주문 순서, 1부터 센 도면 번호, 도면 수), ``ctx`` 는 ``board_ctx`` 가 만든 값이다.

    공정 칸을 손으로 체크한 공정의 도면은 ``state`` 가 ``hand`` 이고 완료로 센다. 다만 파트 계정의 '완료' 칸에는 세지 않는다.
    """
    order_id, key, part = int(row["id"]), entry["key"], ctx["part"]
    snap = MarkSnapshot.from_row(marks.get((order_id, key, part)))
    extra = _card_state(row, entry, snap, ctx)
    sd = row.get("structured_data") or {}
    successors = file_successor(sd)
    item_label, item_spec, item_color = card_item_parts(sd, entry, row)
    alerts = card_alerts(row.get("home_alerts"), entry, ctx["files"][order_id])  # 바뀐 도면에만 싣는다
    alerts = drop_cancel_lines(alerts, row)  # 품목 취소는 cancel_tag 가 말하므로 "바뀜"을 또 붙이지 않는다
    chg = change_tag(alerts)  # 원래 도면으로 돌아간 줄뿐이면 빈 글. 다시 시작 카드는 '도면'을 뺀 restart_chg 를 쓴다
    return {
        "order_id": order_id, "customer_name": row.get("customer_name") or "-", "has_changes": bool(chg), "chg_text": chg, "restart_chg": restart_tag(alerts),
        "hold": drawing_hold(row.get("hold"), sd, entry), "hold_key": (row.get("hold") or {}).get("key", ""),
        "cancel_tag": row.get("item_cancel_tag") or "",  # 품목 취소 표. 확인을 눌렀어도 늘 보인다
        # 시공일 표(home_date_macros.fph_due)에 쓰는 값
        "day_label": row.get("day_label") or "", "day_sub": row.get("day_sub") or "", "day_is_today": bool(row.get("day_is_today")),
        "ship_mark": row.get("ship_mark"),  # 상차 · 희망일 표
        "key": key, "filename": entry.get("filename") or "", "view_url": entry.get("view_url") or "",
        "is_image": is_part_thumb_image(entry),
        "sheet_id": entry.get("sheet_id"), "order_pos": position[0], "no": position[1], "of": position[2],
        "item_label": item_label, "item_spec": item_spec, "item_color": item_color,
        "color": card_color(sd, entry, item_color, part),  # 엣지 · 재단만 색 이름표를 단다. 다른 공정은 None
        "picked_by_name": snap.picked_by_name, "done_by_name": snap.done_by_name, "picked_by_user_id": snap.picked_by_user_id,
        # 수정 제작으로 다시 만드는 도면에는 바뀜 표 대신 "수정 제작"을 단다. 도면 없는 주문은 고른 공정으로 본다
        "rework": key in rework_pick(sd, REWORK_KEYS) or (is_order_entry(entry) and bool(rework_pick(sd, REWORK_STEPS))),
        "others": _other_words(order_id, key, part, marks, ctx["hands"][order_id], ctx),
        "replaced": replaced_info(order_id, entry, ctx["current_keys"][order_id], ctx["by_sheet"], part,
                                  successors.get(key, "")),
        **card_note(ctx, order_id, entry, position[1], successors),  # 펜 기록 칸
        "insp": ctx["insp"].card(row, entry, part), **extra,
        # 도면 없는 주문 카드는 도면 번호와 그림이 없다
        **({"order_card": True, "no": 0, "of": 0, "is_image": False} if is_order_entry(entry) else {"order_card": False}),
    }


def sort_cards(cards: list[dict[str, Any]], part: str, mine: bool = False) -> list[dict[str, Any]]:
    """카드를 할 일 차례로 세운다 — 미정 → 작업 중 → 완료 → 막힘(:func:`sort_rank`). 같은 묶음 안은 주문과 도면 번호 순이다.

    ``mine`` 이면 내가 작업 중인 카드가 맨 앞이다. 엣지와 재단은 같은 상태 안에서 같은 색끼리 모으고 "같은 색 N장"을 단다.
    """
    first = (lambda c: 0 if c.get("in_need") else 1) if mine else (lambda c: 0)
    head = lambda c: (first(c), sort_rank(c, part))  # noqa: E731 — 바로 아래 정렬과 색 묶음에서만 쓰는 한 줄 열쇠다
    return color_runs(sorted(cards, key=lambda c: (*head(c), color_rank(c, part), c["order_pos"], c["no"])), part, head)


def card_counts(cards: list[dict[str, Any]]) -> dict[str, int]:
    """칸에 쓸 수 — 전체 도면 · 작업 중 · 완료 · 안 본 도면 · 남은 도면. 그리지 않은 카드까지 모두 센다.

    ``left`` 는 누가 했든 이 공정이 끝난 도면(완료 · 기본 · 손 체크)을 뺀 수다.
    """
    return {
        "all": len(cards),
        "need": sum(1 for c in cards if c["in_need"]),
        "done": sum(1 for c in cards if c["in_done"]),
        "unseen": bulk_count(cards),  # [모두 기본]의 수와 같다. 막힌 도면은 뺀다
        "left": sum(1 for c in cards if c["state"] not in FINISHED_STATES),
    }


def bulk_count(cards: list[dict[str, Any]]) -> int:
    """[남은 N장 모두 기본]의 수. 막힌 도면과 도면 없는 주문 카드는 한꺼번에 처리하지 않으므로 뺀다.

    창을 여는 스크립트(parts.js 의 bulkable)와 같은 기준이어야 한다.
    """
    return sum(1 for c in cards if c["state"] == "none" and not c.get("order_block") and not c.get("order_card"))


def build_pane_board(pane: dict[str, Any], marks: MarkIndex, ctx: dict[str, Any]) -> dict[str, Any]:
    """날짜 하나의 작업판 — 카드 · 수 · 기다리는 줄 · 제작 완료 수. ``pane`` 은 그 날짜의 줄 묶음, ``marks`` 는 표시 줄 사전이다.

    파트 계정의 작업판에서는 내가 작업 중인 카드를 뺀다. 그 카드는 '내 공정' 탭에 모이고, 뺀 수가 ``mine_out`` 이다. 수와 카드 상한은
    뺀 뒤의 것으로 센다.
    """
    # 여러 날 주문도 카드는 한 번만 그린다
    pane = {**pane, **{k: [r for r in pane.get(k) or [] if not r.get("again")] for k in ("make_rows", "elsewhere_rows", "wait_rows", "done_rows")}}
    cards, elsewhere, out, no_drawing, order_cards = [], [], [], [], 0
    # 남의 공장 도면만 있는 주문도 카드로 만들어 뒤쪽 묶음에 둔다(누를 수 없고 수에도 안 센다)
    for order_pos, row in enumerate([*(pane.get("make_rows") or []), *(pane.get("elsewhere_rows") or [])]):
        files = group_files(row, ctx["files"][int(row["id"])])  # 날짜를 나눈 주문은 그 날 도면만
        if not files:
            no_drawing.append(row)  # 생산 단계 주문은 도면이 없어도 주문 카드가 있어 여기 오지 않는다
            continue
        order_cards += is_order_entry(files[0])
        sd = row.get("structured_data") or {}
        for index, entry in enumerate(files):
            card = build_card(row, entry, (order_pos, index + 1, len(files)), marks, ctx)
            factory = sheet_factory(sd, entry) if ctx["scene"] else ctx["factory"]
            if factory != ctx["factory"]:  # 남의 공장 카드에는 작업하는 사람 이름을 적는다
                card["elsewhere"] = elsewhere_info(card, ctx["part"], factory, marks.get((int(row["id"]), entry["key"], ctx["part"])))
                elsewhere.append(card)
            elif goes_to_mine_tab(card, ctx):  # 내 공장 카드만 뺀다
                out.append(card)
            else:
                cards.append(card)
    away = away_slots(sort_cards([*cards, *out], ctx["part"], ctx["mine"]), out)
    cards = sort_cards(cards, ctx["part"], ctx["mine"])
    elsewhere = sorted(elsewhere, key=lambda c: (c["order_pos"], c["no"]))
    wait_rows = list(pane.get("wait_rows") or [])
    return {
        "key": pane.get("key"),
        "cards": cards[:PART_BOARD_CARD_CAP],
        "hidden": max(0, len(cards) - PART_BOARD_CARD_CAP),
        "counts": card_counts(cards),
        "mine_out": len(out),
        "away": away,
        "bulk": bulk_count(cards),
        "elsewhere": elsewhere[:PART_BOARD_CARD_CAP],
        "elsewhere_head": elsewhere_head(other_factories(ctx["factory"])[0], len(elsewhere)) if elsewhere else "",
        "orders_total": int(pane.get("total") or 0),
        "drawn_orders": len(pane.get("make_rows") or []) - len(no_drawing) - order_cards,  # 진짜 도면이 온 주문만 센다
        "wait_rows": wait_rows,
        "no_drawing_rows": no_drawing,
        "wait_count": len(wait_rows) + len(no_drawing),
        "done_count": len(pane.get("done_rows") or []),
    }


def resolve_board_part(user: Any, requested: Any) -> tuple[str, Optional[str]]:
    """``(보기 모드, 볼 공정)``. 파트 계정은 고른 공정이 자기 것일 때만 그 공정이고, 아니면 맡은 첫 공정이다.

    관리자 · 반장 · 읽기 전용은 고른 공정이고 모르는 값이면 재단이다. 볼 수 없는 사람은 ``("none", None)``.
    """
    mode = part_view_mode(user)
    if mode == VIEW_NONE:
        return mode, None
    text = str(requested or "").strip().lower()
    if mode == VIEW_PART:
        mine = part_account_parts(user)
        # 보기만 하는 엣지는 건너뛴다. 엣지만 맡은 계정은 엣지를 연다
        first = next((p for p in mine if p not in VIEW_ONLY_PARTS), mine[0])
        return mode, text if text in mine else first
    return mode, text if text in PRODUCTION_PART_KEYS else PART_CUT


def board_parts(mode: str, user: Any) -> list[dict[str, str]]:
    """작업판 머리에서 고를 수 있는 공정들. 파트 계정은 맡은 공정만, 나머지는 네 공정 모두다."""
    keys = part_account_parts(user) if mode == VIEW_PART else PRODUCTION_PART_KEYS
    return [{"key": key, "label": PRODUCTION_PART_LABELS[key]} for key in keys]


def build_part_board(db: Any, user: Any, days: dict[str, Any], *, part: Any = None, marks: Optional[list[Any]] = None,
                     today: Optional[datetime.date] = None, factory: Any = None) -> Optional[dict[str, Any]]:
    """날짜 탭의 모든 날짜에 대한 작업판. 볼 수 없는 사람이면 None. 표시 줄을 읽는 쿼리 한 번만 더한다.

    ``marks`` 를 넘기면 다시 읽지 않는다. ``part`` 와 ``factory`` 는 주소에서 고른 값이고, 공장은 관리자만 고를 수 있다. 2공장을 켜면
    ``panes`` 의 날짜마다 남의 공장 카드(``elsewhere``)가 붙고, 수는 내 공장 카드만 센다.
    """
    mode, board_part = resolve_board_part(user, part)
    if board_part is None:
        return None
    panes = list(days.get("panes") or [])
    rows = [row for pane in panes for row in [*(pane.get("make_rows") or []), *(pane.get("elsewhere_rows") or [])]]
    ctx = board_ctx(db, user, rows, mode=mode, part=board_part, marks=marks, today=today, factory=factory,
                    scene_rows=days.get("all_rows") or rows)
    return {**board_head(user, mode, board_part, ctx),
            "panes": {pane.get("key"): build_pane_board(pane, ctx["slots"], ctx) for pane in panes}}


def board_head(user: Any, mode: str, board_part: str, ctx: dict[str, Any]) -> dict[str, Any]:
    """작업판 머리 — :func:`build_part_board` 에서 ``panes`` 를 뺀 값. '내 공정'과 '작업 중' 탭도 이 머리를 쓴다."""
    writable, factory, scene = ctx["writable"], ctx["factory"], ctx["scene"]
    parts = board_parts(mode, user)
    pick = mode == VIEW_PART and len(parts) > 1
    return {
        "mode": mode, "part": board_part, "part_label": PRODUCTION_PART_LABELS[board_part],
        # 고를 수 있는 공정 · 고르기를 보일지 · 주소에 실을 공정(공정을 하나만 맡은 계정은 싣지 않는다)
        "parts": parts, "pick": pick, "url_part": board_part if (mode != VIEW_PART or pick) else None,
        "writable": writable, "mine": ctx["mine"],
        # 보기만 하는 공정은 카드에 단추와 상태 글 없이 도면만 보인다
        # '기본'이 없는 공정은 None
        "view_only": board_part in VIEW_ONLY_PARTS, "cap": PART_BOARD_CARD_CAP, "basic": basic_view(board_part),
        # 보는 공장 · 공장 고르기(2공장을 켰을 때 관리자만) · 주소에 실을 공장
        "factory": factory, "scene": scene, "factory_pick": scene and mode == VIEW_ADMIN, "req_opts": ctx["req"],
        "can_request": can_request_people(user),  # [도면 수정 요청] 창을 둘 사람
        "url_factory": factory if scene and mode == VIEW_ADMIN else None,
    }
