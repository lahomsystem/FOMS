"""분할시공 주문의 휴대폰 카드와 현장 상세를 보고 있는 날의 차수에 맞춘다."""

from __future__ import annotations

import datetime
from typing import Any, Iterable, NamedTuple, Optional

from sqlalchemy import select

from foms.services.split_install.view import SplitView, day_words, split_install
from foms.core.order_doc import read_doc
from foms.services.construction.drawing_glance import drawing_glance
from foms.services.construction.my_drawings import other_people_drawing_keys
from foms.services.construction_dashboard_display import _is_drawing_file_entry, _url_from_file_entry
from foms.services.drawing_confirm_cleanup import resolve_final_drawing_files
from foms.services.orders.construction_visit import VISITED_STATUS
from foms.services.orders.drawing_fix import fix_ident
from foms.services.production.change_tag import transfer_targets
from foms.services.production.part_mark_rules import topic_particle
from foms.services.production_change_alerts import is_hotfix_transfer
from models import OrderConstructionAttempt


def fetch_visit_evidences(db: Any, order_ids: list[int]) -> list[tuple[int, dict[str, Any]]]:
    """여러 주문에서 제품 일부만 끝낸 방문의 증빙을 (주문 번호, 증빙)으로 한 번에 읽는다."""
    rows = db.execute(select(OrderConstructionAttempt.order_id, OrderConstructionAttempt.evidence)
                      .where(OrderConstructionAttempt.order_id.in_(order_ids), OrderConstructionAttempt.status == VISITED_STATUS))
    return [(order_id, evidence) for order_id, evidence in rows if isinstance(evidence, dict)]


def _is_crew(user: Any) -> bool:
    return getattr(user, "team", None) == "CONSTRUCTION"


def _ours(split: SplitView, products: Iterable[Any]) -> list[Any]:
    """우리 기사님이 시공하는 제품. 외주 제품은 시공 끝 표시가 남지 않아 끝났는지 볼 때 뺀다."""
    return [one for one in products if one.ref not in split.outside]


def _start_note(split: SplitView, one: Any) -> str:
    """``냉장고장은 1월 6일에 시작합니다.``"""
    names = " · ".join(product.name for product in _ours(split, one.products) or one.products)
    return f"{topic_particle(names)} {day_words(one.day)}에 시작합니다."


def _hold_start(card: dict, split: SplitView, today: str, photos_needed: int) -> None:
    """아직 오지 않은 차수의 카드에서 앞 차수의 방문과 사진을 지우고, 시작 단추 대신 시작하는 날을 적는다."""
    before = [product for one in split.rounds if one.no < split.now.no for product in _ours(split, one.products)]
    if split.now.day <= today or card["phase"] not in ("wait", "doing"):
        return
    is_earlier_visit = card["phase"] == "doing" and not all(product.is_done for product in before)
    if is_earlier_visit:
        card.update(phase="wait", phase_label="시공대기", is_now=False, photos_after=0, photos_before=0,
                    photos_after_left=photos_needed, signed=False, evidence_ready=False, evidence_missing=["after", "signature"])
    if card["phase"] == "wait" and not card["start_blocked"] and (is_earlier_visit or any(one.is_done for one in before)):
        card["split_wait"] = _start_note(split, split.now)


def _close_round(card: dict, split: SplitView, order: Any, *, day: str, today: str, is_office: bool) -> bool:
    """이번 차수가 끝났으면 ``1차 시공 끝`` 카드로 바꾸고 남은 차수를 적는다. 주문이 모두 끝난 카드는 그대로 둔다."""
    ours = _ours(split, split.now.products)
    is_over = card["day_done"] or (not is_office and card["phase"] != "done" and bool(ours) and all(one.is_done for one in ours))
    if not is_over:
        return False
    card.update(phase="done", phase_label=f"{split.now.no}차 시공 끝", day_done=True, is_now=False, start_blocked=False)
    later = next((one for one in split.rounds if one.no > split.now.no and not one.is_done), None)
    rest = split_install(order, later.day, "남은 시공", is_office=is_office) if later else None
    if not later or not rest:
        return True
    card["split"] = split._replace(rows=rest.rows)
    if later.day > today and (is_office or _ours(split, later.products)):
        card["split_over"] = ("오늘 할 일은 끝났습니다. " if day == today else "") + _start_note(split, later)
    return True


def _changed_in_round(doc: dict[str, Any], split: SplitView) -> dict[str, Any]:
    """다른 차수 도면만 바꾼 전달을 뺀 도면 이력. 이번 차수 도면이 바뀐 날만 단추에 적으려는 것이다."""
    aside = {fix_ident(entry) for entry in doc.get("drawing_current_files") or []
             if isinstance(entry, dict) and entry.get("key") in split.elsewhere}
    history = [entry for entry in doc.get("drawing_transfer_history") or []
               if not (is_hotfix_transfer(entry) and (targets := set(transfer_targets(entry))) and targets <= aside)]
    return {**doc, "drawing_transfer_history": history}


class RoundDrawings(NamedTuple):
    """이번 차수의 도면 수와, 다른 차수 도면만 바꾼 전달을 뺀 도면 글(``drawing_glance``)."""

    count: int
    glance: dict[str, Any]


def round_drawings(order: Any, split: SplitView, *, user: Any = None, day: str = "", today: datetime.date) -> Optional[RoundDrawings]:
    """이번 차수의 도면. 어느 제품 도면인지 모르는 것도 센다. 최종 도면이 없는 집은 ``None``.

    시공팀 ``user`` 를 주면 그날 그 사람이 맡지 않은 제품의 도면을 뺀다.
    """
    doc = read_doc(order.structured_data)
    files = [entry for entry in resolve_final_drawing_files(doc) if _is_drawing_file_entry(entry)]
    if not files:
        return None
    hidden = other_people_drawing_keys(order, user, day, files) if _is_crew(user) else set()
    count = len({entry["key"] for entry in files} - split.elsewhere - hidden)
    return RoundDrawings(count, drawing_glance(_changed_in_round(doc, split), today=today))


def _count_drawings(card: dict, split: SplitView, order: Any, *, user: Any, day: str, today: datetime.date) -> None:
    """도면 단추에 적을 이번 차수의 도면 수와 바뀐 날."""
    seen = round_drawings(order, split, user=user, day=day, today=today)
    if seen is None:
        return
    card["split_drawings"] = seen.count
    if card.get("drawing_changed"):
        card.update(drawing_text=seen.glance["text"], drawing_changed=seen.glance["changed"])


def _add_proofs(db: Any, closed: list[tuple[dict, SplitView]], photos_needed: int) -> None:
    """마친 차수의 방문에 올린 사진 수와 서명. 카드가 몇 장이든 한 번에 읽는다."""
    saved: dict[int, list[dict]] = {}
    for order_id, evidence in fetch_visit_evidences(db, [card["id"] for card, _split in closed]) if closed else ():
        saved.setdefault(order_id, []).append(evidence)
    for card, split in closed:
        refs = {product.ref for product in split.now.products}
        visits = [one for one in saved.get(card["id"], []) if refs & set((one.get("visit") or {}).get("item_uids") or ())]
        if visits:
            after = len({photo for one in visits for photo in one.get("after") or []})
            signed = any(one.get("signature_att_id") for one in visits)
            card.update(split_photos=after, photos_after=after, photos_after_left=max(0, photos_needed - after), signed=signed)


def attach_split(db: Any, cards: list[dict], rows: Iterable[Any], *, user: Any, day: str, today: datetime.date, photos_needed: int) -> None:
    """분할시공 카드에 차수와 안내 글을 단다. 분할시공이 아니거나 AS 로 가는 날이면 카드를 그대로 둔다.

    ``rows`` 는 카드를 만든 그날 줄이다. ``split`` 은 배지와 차수 줄, ``split_wait`` 는 시작 단추 대신 보일 글,
    ``split_over`` 는 마친 뒤의 글, ``split_photos`` 는 마친 차수에 올린 사진 수, ``split_drawings`` 는 도면 수다.
    """
    is_office = not _is_crew(user)
    orders = {row.order.id: row.order for row in rows}
    closed = []
    for card in cards:
        order = orders[card["id"]]
        split = None if card.get("as_visit") else split_install(order, day, is_office=is_office)
        if split is None:
            continue
        card["split"] = split
        _count_drawings(card, split, order, user=user, day=day, today=today)
        if _close_round(card, split, order, day=day, today=today.isoformat(), is_office=is_office):
            closed.append((card, split))
        else:
            _hold_start(card, split, today.isoformat(), photos_needed)
    _add_proofs(db, closed, photos_needed)


def keys_by_view(order: Any) -> dict[Optional[str], str]:
    """지금 도면의 크게 보기 주소 → 도면 key. 도면 미리보기에는 key 가 없어 주소로 맞춘다."""
    files = [entry for entry in read_doc(order.structured_data).get("drawing_current_files") or [] if isinstance(entry, dict)]
    return {_url_from_file_entry(entry): str(entry.get("key") or "") for entry in files}


def keep_other_rounds(site: dict, order: Any, hidden: set[str]) -> set[str]:
    """시공팀에게 감출 도면에서 다른 차수의 도면을 뺀다. 감추지 않고 접어서 보인다."""
    split = site.get("split")
    if not split or not hidden:
        return hidden
    keys = keys_by_view(order)
    return {view for view in hidden if keys.get(view) not in split.elsewhere}


def arrange_drawings(site: dict, order: Any, drawings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """현장 상세의 도면을 이번 차수, 다른 차수의 차례로 세운다. 도면마다 ``key`` 와 ``is_other`` 를 단다."""
    split = site.get("split")
    if not split:
        return drawings
    keys = keys_by_view(order)
    marked = [{**one, "key": keys.get(one["url"], ""), "is_other": keys.get(one["url"]) in split.elsewhere} for one in drawings]
    arranged = sorted(marked, key=lambda one: one["is_other"])
    checklist = site.get("checklist")
    if checklist:  # 체크리스트에 적는 도면 번호도 바뀐 차례를 따른다
        numbers = {one["url"]: number for number, one in enumerate(arranged, 1)}
        site["checklist"] = {**checklist, "sheets": [{**sheet, "no": numbers.get(sheet["view"], sheet["no"])} for sheet in checklist["sheets"]]}
    return arranged
