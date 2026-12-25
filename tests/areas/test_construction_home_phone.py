"""휴대폰 홈 · 하루 카드 · 끝낸 사진 · AS 방문 값 · 취소 단추가 옛 코드와 새 코드에서 똑같은지 나란히 불러 견준다."""
from __future__ import annotations

import copy
import datetime as dt
from itertools import product
from typing import Any

import pytest
from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from foms.areas.construction_home.queries import done_records
from foms.areas.construction_home.queries.tablet_days import fetch_day_orders as new_day_orders
from foms.areas.construction_home.service import as_visit_done as new_as
from foms.areas.construction_home.service import done_photos as new_photos
from foms.areas.construction_home.service import phone_home as new_phone
from foms.areas.construction_home.service import undo_screen as new_undo
from foms.services.construction import as_visit_done as old_as
from foms.services.construction import done_photos as old_photos
from foms.services.construction import phone_home as old_phone
from foms.services.construction import undo_screen as old_undo
from foms.services.construction.tablet_first import fetch_day_orders as old_day_orders
from foms.services.orders.as_installer_done import INSTALLER_DONE_KEY
from models import Order, OrderAttachment
from tests.support.construction_home_seed import DAYS, TODAY, VIEWERS, Seeded, same, seeded
from tools.qa.fixtures.construction import HELPER, INSTALLER

__all__ = ["seeded"]

_REAL_DAYS = [day for day in DAYS if day and day != "모름"]


def _home(module: Any, seeded: Seeded, who: str | None, **more: Any) -> dict:
    """그 사람이 연 휴대폰 홈."""
    return module.build_phone_home(db_session, user=seeded.user(who), **{"mine_only": False, "today": TODAY, **more})


def test_phone_home_is_the_same(seeded: Seeded) -> None:
    """누가 어느 날을 열어도 카드 · 주간 띠 · 고리 · 다음 날 · 쿼리 수가 같다."""
    cards = labels = rings = 0
    for (who, mine), day in product(VIEWERS, DAYS):
        found = same(*(lambda module=module: _home(module, seeded, who, mine_only=mine, selected=day)
                       for module in (old_phone, new_phone)), case=(who, mine, day))
        cards += len(found["cards"])
        labels += bool(found["week"]["label"])
        rings += found["ring"] is not None
    assert cards > 100 and labels > 10 and rings > 5


def test_phone_home_choices_are_the_same(seeded: Seeded) -> None:
    """시공자 칸 · 협력사 칸을 골라도 같다."""
    partner = str(seeded.user("partner").partner_org_id)
    for worker, org, day in product(("", INSTALLER, HELPER, "홍길동"), ("", partner), ("2026-12-16", "2026-12-18")):
        same(*(lambda module=module: _home(module, seeded, "admin", worker=worker, partner_org=org, selected=day)
               for module in (old_phone, new_phone)), case=(worker, org, day))


@pytest.mark.parametrize(("name", "size"), [("DAY_ROWS_LIMIT", 3), ("DAY_ROWS_CAP", 4)])
def test_phone_home_at_the_cap_is_the_same(
    seeded: Seeded, monkeypatch: pytest.MonkeyPatch, name: str, size: int,
) -> None:
    """카드 상한이나 주간 줄 상한에 닿아도 남은 수 · 고리가 같다."""
    for module in (old_phone, new_phone):
        monkeypatch.setattr(module, name, size)
    more = set()
    for who, mine in VIEWERS:
        more.add(same(*(lambda module=module: _home(module, seeded, who, mine_only=mine)
                        for module in (old_phone, new_phone)), case=(who, mine))["more"])
    assert name != "DAY_ROWS_LIMIT" or True in more


@pytest.mark.parametrize("today", [dt.date(2026, 12, 16), dt.date(2026, 12, 28), dt.date(2027, 1, 1), dt.date(2027, 1, 4)])
def test_week_strip_across_the_year_is_the_same(seeded: Seeded, today: dt.date) -> None:
    """해와 달이 바뀌는 주에도 기간 글 · 앞뒤 주 · 공휴일 표시가 같다."""
    for day in ("2025-12-31", "2026-11-30", "2026-12-25", "2026-12-31", "2027-01-01", "2027-01-08"):
        same(*(lambda module=module: _home(module, seeded, None, selected=day, today=today)
               for module in (old_phone, new_phone)), case=(today, day))


def test_day_cards_are_the_same(seeded: Seeded) -> None:
    """그날 줄로 바로 만든 카드의 차례와 칸 값이 같다."""
    phases = set()
    for day, today in product(_REAL_DAYS, (TODAY, None)):
        cards = same(*(lambda module=module, fetch=fetch: module.build_day_cards(
            fetch(db_session, [], [day]), day=day, today=today,
        ) for module, fetch in ((old_phone, old_day_orders), (new_phone, new_day_orders))), case=(day, today))
        phases |= {card["phase"] for card in cards}
    assert phases == set(new_phone.PHASE_LABELS)


def _link_as_photos(seeded: Seeded) -> None:
    """AS 완료 사진을 완료 줄에 묶고, 지운 사진과 동영상을 하나씩 더한다."""
    for name in ("에이손님오늘끝", "에이손님담당오늘끝"):
        order = seeded.order(name)
        log_id = new_as.installer_done_entry(order.structured_data, new_as.current_cycle(order.structured_data))["id"]
        for photo in db_session.query(OrderAttachment).filter_by(order_id=order.id, category="as"):
            photo.as_log_id = log_id
        for number, more in enumerate(({"file_type": "video"}, {"deleted_at": dt.datetime(2026, 12, 16)})):
            db_session.add(OrderAttachment(**{
                "order_id": order.id, "filename": f"{number}.png", "file_type": "image", "category": "as", "file_size": 1,
                "storage_key": f"orders/{order.id}/as/{number}.png", "as_log_id": log_id, **more}))
    db_session.commit()


def _finish_at_office(seeded: Seeded) -> None:
    """어제 끝낸 AS 를 사무실에서 끝낸 건으로 바꾼다 — 기사가 쓴 완료 줄을 가리키는 값만 없다."""
    order = seeded.order("에이손님어제끝")
    sd = copy.deepcopy(order.structured_data)
    new_as.current_cycle(sd).pop(INSTALLER_DONE_KEY)
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()


def test_as_visit_view_is_the_same(seeded: Seeded) -> None:
    """모든 집에서 AS 접수 글 · 끝낸 기록 · 누를 수 있는 단추 · 못 누르는 까닭 · 쿼리 수가 같다."""
    _link_as_photos(seeded)
    _finish_at_office(seeded)
    states, denied, photos, modify = set(), 0, 0, set()
    numbers = [order.id for order in seeded.orders()]
    for number, who, can_act, day in product(
        numbers, ("admin", "installer", "as_installer", "sales"), (True, False), ("2026-12-16", "2026-12-17"),
    ):
        view = same(*(lambda module=module: module.build_as_done_view(
            db_session.get(Order, number), seeded.user(who), day, can_act=can_act, db=db_session,
        ) for module in (old_as, new_as)), case=(number, who, can_act, day))
        states.add(view["state"])
        denied += bool(view["deny"])
        photos += len((view["done"] or {}).get("photos", ()))
        modify.add(view["can_modify"])
    assert states == {new_as.STATE_OPEN, new_as.STATE_DONE_INSTALLER, new_as.STATE_DONE_OFFICE}
    assert denied and photos and modify == {True, False}


def test_as_visit_reads_are_the_same(seeded: Seeded) -> None:
    """AS 접수한 사람과 완료 사진을 같은 쿼리로 찾는다. DB 를 넘기지 않으면 읽지 않는다."""
    _link_as_photos(seeded)
    found = 0
    for number in [order.id for order in seeded.orders()]:
        sd = db_session.get(Order, number).structured_data
        for db in (db_session, None):
            person = same(*(lambda load=load: getattr(load(db, sd), "id", None)
                            for load in (old_as._load_by_user, done_records.load_by_user)), case=number)
            found += person is not None
        for log_id in {str((new_as.installer_done_entry(sd, new_as.current_cycle(sd)) or {}).get("id")), "없는줄"}:
            same(*(lambda load=load: [photo.id for photo in load(db_session, number, log_id)]
                   for load in (old_as._load_attachments, done_records.load_attachments)), case=(number, log_id))
        same(*(lambda module=module: module.build_as_done_view(db_session.get(Order, number), None, "2026-12-16")
               for module in (old_as, new_as)), case=number)
    assert found


def test_done_photos_are_the_same(seeded: Seeded) -> None:
    """모든 집에서 사진 묶음과 서명 표시, 지난 방문 증빙까지 같다."""
    _link_as_photos(seeded)
    labels, signed = set(), 0
    for number in [order.id for order in seeded.orders()]:
        groups = same(*(lambda module=module: module.build_done_photos(db_session, db_session.get(Order, number))
                        for module in (old_photos, new_photos)), case=number)
        labels |= {group["label"] for group in groups}
        photo_ids = [row.id for row in db_session.query(OrderAttachment).filter_by(order_id=number)]
        for ids in ([], photo_ids):
            marked = same(*(lambda module=module: _marked(module, number, ids) for module in (old_photos, new_photos)), case=number)
            signed += sum(item["is_signature"] for item in marked)
    assert labels == {"시공 전 사진", "시공 후 사진", "고객 서명", "AS 완결 사진"}
    assert signed


def _marked(module: Any, number: int, ids: list[int]) -> list[dict]:
    """서명 표시를 단 첨부 목록."""
    items = [{"id": photo_id} for photo_id in ids]
    module.mark_signatures(db_session, db_session.get(Order, number), items)
    return items


def test_undo_buttons_are_the_same(seeded: Seeded) -> None:
    """줄마다 붙는 취소 단추와 오늘 시공 못 한 집이 사람 · 날마다 같다."""
    buttons = failed = 0
    numbers = [order.id for order in seeded.orders()]
    for who, today in product(("admin", "installer", "as_installer", "sales", None), (TODAY, dt.date(2026, 12, 14), dt.date(2026, 12, 17))):
        rows = same(*(lambda module=module: _with_undo(module, seeded, who, today, numbers) for module in (old_undo, new_undo)),
                    case=(who, today))
        buttons += sum(row["undo"] is not None for row in rows)
        for shown in ([], numbers[:3], numbers):
            failed += len(same(*(lambda module=module: module.failed_today(db_session, seeded.user(who), today, shown)
                                 for module in (old_undo, new_undo)), case=(who, today, shown)))
    assert buttons and failed


def _with_undo(module: Any, seeded: Seeded, who: str | None, today: dt.date, numbers: list[int]) -> list[dict]:
    """취소 단추 값을 붙인 줄. 주문이 없는 줄도 하나 넣는다."""
    rows = [{"id": number} for number in (*numbers, 0)]
    module.attach_undo(rows, [db_session.get(Order, number) for number in numbers], seeded.user(who), today)
    return rows
