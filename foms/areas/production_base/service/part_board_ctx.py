"""작업판 카드를 만들 때 함께 쓰는 자료(도면 · 표시 줄 · 막힘 · 펜 기록)를 한 번에 모은다."""

from __future__ import annotations

import datetime
from typing import Any, Iterable, Iterator, Optional

from sqlalchemy import or_, select

from foms.areas.production_base.service import mark_crew as mc
from foms.areas.production_base.service.drawing_notes_read import board_notes
from foms.areas.production_base.service.factory_scope import board_factory, scene_on
from foms.areas.production_base.service.finish_offer import (
    card_finish,
    is_inspect_account,
)
from foms.areas.production_base.service.inspect_photo_board import BoardPhotos
from foms.areas.production_base.service.order_card import is_order_entry, row_files
from foms.areas.production_base.service.part_access import (
    VIEW_PART,
    can_revert_completed,
    own_parts,
    part_view_mode,
    writable_parts,
)
from foms.areas.production_base.service.part_card_state import hand_cell, order_block
from foms.areas.production_base.service.part_constants import (
    MARK_STATE_NEED,
    PRODUCTION_PART_KEYS,
)
from foms.areas.production_base.service.part_mark_notes import actor_name
from foms.areas.production_base.service.restart_card import old_held, stands
from foms.services.datetime_kst import get_today_kst
from foms.services.orders.drawing_factory import sheet_factory
from foms.services.orders.drawing_fix import blocked, file_successor
from foms.services.orders.drawing_fix_requests import board_request_options
from models import ProductionPartMark

MarkIndex = dict[tuple[int, str, str], Any]
SheetIndex = dict[tuple[int, str], list[Any]]


def fetch_part_marks(db: Any, order_ids: Iterable[int], *, touched: Iterable[int] = (),
                     since: Optional[datetime.datetime] = None) -> list[Any]:
    """주문들의 표시 줄 전부를 쿼리 한 번으로 읽는다. 다른 공정 줄에도 쓰므로 네 공정을 모두 읽는다.

    ``touched`` 와 ``since``(UTC naive)를 주면 그 뒤에 손댄 줄이 있는 주문의 줄도 같은 쿼리로 읽는다. '내 공정' 탭이 이미 제작 완료된
    주문에서 오늘 끝낸 도면을 보일 때 쓴다.
    """
    ids = sorted({int(i) for i in order_ids})
    late = sorted({int(i) for i in touched} - set(ids)) if since is not None else []
    if not ids and not late:
        return []
    found = [ProductionPartMark.order_id.in_(ids)] if ids else []
    if late:  # 쿼리를 늘리지 않고 하위 질의로 고른다
        recent = select(ProductionPartMark.order_id).where(ProductionPartMark.order_id.in_(late),
                                                           ProductionPartMark.updated_at >= since)
        found.append(ProductionPartMark.order_id.in_(recent))
    return db.query(ProductionPartMark).filter(or_(*found)).all()


def index_marks(marks: Iterable[Any]) -> tuple[MarkIndex, SheetIndex]:
    """표시 줄을 두 사전으로 — ``{(주문, 도면 key, 공정): 줄}`` 과 ``{(주문, 시트 신원): [줄…]}``.

    직접 올린 파일도 옛 도면을 이을 수 있게 둘째 사전에는 모든 줄을 ``file:<key>`` 로도 넣는다. 시트 id 에는 ``:`` 가 없어 겹치지 않는다.
    """
    by_slot: MarkIndex = {}
    by_sheet: SheetIndex = {}
    for row in marks:
        by_slot[(int(row.order_id), str(row.drawing_key), str(row.part))] = row
        by_sheet.setdefault((int(row.order_id), f"file:{row.drawing_key}"), []).append(row)
        if row.sheet_id:
            by_sheet.setdefault((int(row.order_id), str(row.sheet_id)), []).append(row)
    return by_slot, by_sheet


def order_marks_of(marks: Iterable[Any]) -> dict[int, list[Any]]:
    """표시 줄을 주문마다 묶는다."""
    out: dict[int, list[Any]] = {}
    for row in marks:
        out.setdefault(int(row.order_id), []).append(row)
    return out


def board_ctx(db: Any, user: Any, rows: list[dict[str, Any]], *, mode: str, part: str, marks: Optional[list[Any]] = None,
              today: Optional[datetime.date] = None, factory: Any = None,
              scene_rows: Optional[Iterable[dict[str, Any]]] = None) -> dict[str, Any]:
    """카드를 만들 줄(``rows``)에 필요한 자료를 모아 ``build_card`` 에 넘길 dict 로 준다.

    ``marks`` 를 넘기면 표시 줄을 다시 읽지 않는다. ``factory`` 는 관리자가 고른 공장이고 다른 사람은 자기 공장이다. ``scene_rows`` 는
    2공장 카드를 켤지 볼 행이다(없으면 ``rows``).
    """
    # 도면이 없는 생산 단계 주문은 주문 카드 하나로 본다. 펜 기록과 옛 도면 잇기는 진짜 도면만 쓴다
    files = {int(row["id"]): row_files(row) for row in rows}
    drawn = {oid: [e for e in entries if not is_order_entry(e)] for oid, entries in files.items()}
    if marks is None:
        marks = fetch_part_marks(db, (oid for oid, entries in files.items() if entries))
    by_slot, by_sheet = index_marks(marks)
    order_marks = order_marks_of(marks)
    factory = board_factory(user, factory)
    scene = scene_on((r.get("structured_data") or {} for r in (rows if scene_rows is None else scene_rows)), factory)
    lead = can_revert_completed(user)  # 보류 까닭 글이 보류를 풀 수 있는 사람인지에 따라 다르다
    return {
        "part": part, "mine": mode == VIEW_PART, "writable": part in writable_parts(user), "user_id": getattr(user, "id", None),
        "lead": lead,
        "viewer_name": actor_name(user), "factory": factory, "scene": scene,
        "own_parts": own_parts(user),
        "files": files, "today": today or get_today_kst(), "order_marks": order_marks,
        "by_sheet": by_sheet, "current_keys": {oid: {e["key"] for e in entries} for oid, entries in drawn.items()},
        "blocks": {int(row["id"]): order_block(row, lead=lead) for row in rows},  # 주문 전체가 막힌 까닭
        "fix": {int(row["id"]): blocked(row.get("structured_data") or {}) for row in rows},  # 도면마다 막힌 까닭
        "notes": board_notes(db, drawn),  # 펜 기록. 스위치가 꺼졌으면 읽지 않는다
        "req": board_request_options(user, rows),  # [도면 수정 요청] 창의 고를 것
        "hands": {int(row["id"]): {p: hand_cell(row.get("structured_data") or {}, order_marks.get(int(row["id"]), []), p)
                                   for p in PRODUCTION_PART_KEYS} for row in rows},
        "slots": by_slot,
        "finish": _finish_offers(user, rows, order_marks),
        "insp": BoardPhotos(db, user, rows),  # 검수 카드를 만들 때만 읽는다
    }


def _finish_offers(user: Any, rows: list[dict[str, Any]], order_marks: dict[int, list[Any]]) -> dict[int, Any]:
    """검수 담당의 완료 카드에 [제작 완료]를 달 자료. 생산 단계이고 막히지 않은 주문만 담는다. 다른 사람이면 빈 사전이다."""
    if not is_inspect_account(user):
        return {}
    return {int(row["id"]): card_finish(row.get("structured_data") or {}, order_marks.get(int(row["id"]), []), user, order_id=int(row["id"]),
                                        groups=row.get("date_groups") or [])  # 지방 주문의 상차일까지 본 날짜 묶음
            for row in rows if row.get("home_view") == "prod" and not order_block(row)}


def for_part(ctx: dict[str, Any], user: Any, part: str) -> dict[str, Any]:
    """같은 자료를 다른 공정으로 볼 때 쓰는 얕은 사본. ``part`` 와 ``writable`` 만 바뀐다."""
    return {**ctx, "part": part, "writable": part in writable_parts(user)}


def card_rows(rows: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """'내 공정' · '작업 중' 탭과 탭 숫자가 카드를 세는 줄. 날짜와 상관없이 생산 단계 주문 전부다."""
    return [row for row in rows if row.get("home_view") == "prod"]


def factory_files(row: dict[str, Any], files: list[dict[str, Any]], *, factory: int, scene: bool) -> list[tuple[int, dict[str, Any]]]:
    """그 주문의 도면 가운데 보는 공장의 것만 ``[(1부터 센 도면 번호, 항목)]`` 으로. 작업판과 공장 판정이 같다."""
    sd = row.get("structured_data") or {}
    return [(index + 1, entry) for index, entry in enumerate(files)
            if (sheet_factory(sd, entry) if scene else factory) == factory]


def _sheet_slots(rows: Iterable[dict[str, Any]], *, factory: int, scene: bool) -> Iterator[tuple[int, dict[str, Any], set[str], str, str]]:
    """보는 공장의 도면 × 공정을 하나씩 낸다 — ``(주문 번호, 도면 항목, 그 주문의 도면 이름표들, 이어받은 옛 도면, 공정)``."""
    for row in card_rows(rows):
        files = row_files(row)  # 도면 없는 생산 단계 주문은 주문 카드 하나
        keys, succ = {str(e["key"]) for e in files}, file_successor(row.get("structured_data"))
        for _no, entry in factory_files(row, files, factory=factory, scene=scene):
            for part in PRODUCTION_PART_KEYS:
                yield int(row["id"]), entry, keys, succ.get(str(entry["key"]), ""), part


def held_counts(rows: Iterable[dict[str, Any]], marks: Iterable[Any], user: Any, *, factory: int, scene: bool) -> dict[str, int]:
    """탭 숫자 ``{"mine", "crew"}``. ``mine`` 은 내가 작업 중인 도면 수, ``crew`` 는 누구든 작업 중인 도면 수다. 보는 공장 것만 센다.

    파트 계정의 ``mine`` 에는 도면이 바뀌어 다시 시작해야 하는 카드도 넣는다. '내 공정' 탭이 그 카드를 보이기 때문이다.
    """
    slots, by_sheet = index_marks(marks)
    uid = getattr(user, "id", None)
    mine_parts = set(writable_parts(user))
    restart_parts = mine_parts if part_view_mode(user) == VIEW_PART else set()  # 다시 시작 카드는 파트 계정의 '내 공정'에만 있다
    mine = crew = 0
    for oid, entry, keys, replaced, part in _sheet_slots(rows, factory=factory, scene=scene):
        mark = slots.get((oid, str(entry["key"]), part))
        if part in restart_parts:
            mine += stands(mark, uid, old_held(oid, entry, keys, by_sheet, part, uid, replaced))
        if mark is None or str(mark.state or "") != MARK_STATE_NEED:
            continue
        people = mc.crew_of(mark)
        crew += any(not mc.is_done(m) for m in people)
        mine += part in mine_parts and mc.share_of(people, uid) == mc.SHARE_HELD
    return {"mine": mine, "crew": crew}
