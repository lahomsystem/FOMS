"""완료 목록: 줄에 붙는 사진의 차례 · 주소 · 올린 쪽 · 서명, 그리고 설치 기사의 올리기 권한."""
from __future__ import annotations

import datetime
from types import SimpleNamespace

import pytest

from db import db_session
from tests.support.completion_answer_seed import add_order, add_photo, add_user, ask, fix_today, login


def _at(hour: int, day: int = 15) -> datetime.datetime:
    return datetime.datetime(2026, 12, day, hour, 0)


def _doc(installer_id: int, as_writer_id: int) -> dict:
    """AS 를 한 번 다녀온 문서. L1 은 AS 담당, L2 는 설치 기사가 적었다."""
    return {
        "shipment": {
            "construction_workers": ["시험기사일"],
            "as_log": [
                {"id": "L1", "ts": "2026-12-15T00:00:00", "by_id": as_writer_id, "type": "note", "text": "접수"},
                {"id": "L2", "ts": "2026-12-15T00:00:00", "by_id": installer_id, "type": "note", "text": "방문"},
                {"id": "c1", "ts": "2026-12-15T02:00:00", "by": "시험기사일", "type": "completion", "round": 1,
                 "text": "다녀옴"},
                {"id": "v1", "ts": "2026-12-15T03:00:00", "by": "시험사무", "type": "verdict", "round": 1,
                 "verdict": "resolved", "text": ""},
            ],
        },
        "construction_fail_history": [
            {"id": "f1", "failed_at": "2026-12-11T05:30:00", "failed_by": "시험기사일", "reason": "site_issue"},
        ],
    }


@pytest.fixture
def house(client, app, monkeypatch):
    """일부러 올린 차례와 번호 차례를 뒤섞어 사진을 단 주문."""
    fix_today(monkeypatch)
    boss = add_user("boss_one", "시험관리자", "CS", role="ADMIN")
    installer = add_user("inst_one", "시험기사일", "CONSTRUCTION")
    writer = add_user("as_one", "시험접수", "CS")
    order = add_order(_doc(installer.id, writer.id), as_axis_status="resolved",
                      erp_construction_date="2026-12-14")
    photos = {
        "late": add_photo(order, "late", created_at=_at(5), user_id=installer.id),
        "early": add_photo(order, "early", created_at=_at(4)),
        "by_user": add_photo(order, "by_user", "as", created_at=_at(1), user_id=installer.id),
        "by_as_staff": add_photo(order, "by_as_staff", "as", created_at=_at(2), as_log_id="L1"),
        "by_log": add_photo(order, "by_log", "as", created_at=_at(3), as_log_id="L2"),
        "nobody": add_photo(order, "nobody", "as", created_at=_at(6), storage_key="", file_type=""),
        "fail_day": add_photo(order, "fail_day", created_at=_at(3, day=11)),
    }
    add_photo(order, "drawing", "drawing")
    add_photo(order, "signature_new", created_at=_at(7))
    made = {"order": SimpleNamespace(id=order.id), "ids": {name: photo.id for name, photo in photos.items()}}
    login(client, boss)
    return made


def _row(client) -> dict:
    return ask(client)["orders"][0]


def test_construction_photos_come_first_in_upload_order(client, house) -> None:
    names = ["fail_day", "early", "late", "by_user", "by_as_staff", "by_log", "nobody"]
    assert [p["id"] for p in _row(client)["construction_photos"]] == [house["ids"][n] for n in names]


def test_photo_counts_and_uploader_side(client, house) -> None:
    row = _row(client)
    assert (row["photo_count"], row["as_photo_count"]) == (3, 4)
    sides = {p["filename"]: p["uploader_side"] for p in row["construction_photos"]}
    assert sides == {
        "fail_day.jpg": None, "early.jpg": None, "late.jpg": None, "by_user.jpg": "installer",
        "by_as_staff.jpg": "as_staff", "by_log.jpg": "installer", "nobody.jpg": "as_staff",
    }


def test_whole_photo_row(client, house) -> None:
    photo = next(p for p in _row(client)["construction_photos"] if p["filename"] == "early.jpg")
    assert photo == {
        "id": house["ids"]["early"], "filename": "early.jpg", "file_type": "image/jpeg",
        "category": "construction", "uploader_side": None, "storage_key": "seed/early.jpg",
        "view_url": "/api/files/view/seed/early.jpg", "small_url": "/api/files/thumb/seed/early.jpg",
        "download_url": "/api/files/download/seed/early.jpg", "created_at": "2026-12-15 13:00",
    }


def test_photo_without_stored_file_has_empty_addresses(client, house) -> None:
    photo = next(p for p in _row(client)["construction_photos"] if p["filename"] == "nobody.jpg")
    assert (photo["view_url"], photo["download_url"], photo["small_url"]) == ("", "", None)
    assert photo["file_type"] == "image"


def test_signature_needs_the_id_written_on_the_order(client, house) -> None:
    assert _row(client)["signature"] is None


def test_visit_and_unfinished_day_photos_carry_view_addresses(client, house) -> None:
    add_photo(house["order"], "verdict_photo", "as", as_log_id="c1")
    body = ask(client)
    assert [p["view_url"] for p in body["work_days"][0]["photos"]] == ["/api/files/view/seed/fail_day.jpg"]
    visit_views = [p["view_url"] for p in body["as_visits"][0]["photos"]]
    assert visit_views == ["/api/files/view/seed/verdict_photo.jpg"]


def test_installer_can_upload_construction_photos_on_the_page(client, house) -> None:
    installer = add_user("inst_two", "시험기사이", "CONSTRUCTION")
    login(client, installer)
    html = client.get("/erp/completion").get_data(as_text=True)
    assert 'data-can-upload="true"' in html


def _order_row(client, order_id: int) -> dict:
    return next(row for row in ask(client)["orders"] if row["id"] == order_id)


def _unlinked_photo_sides(client, log: list) -> list[str]:
    """올린 사람도 AS 기록도 적히지 않은 AS 사진 하나를 단 주문에서, 사진을 올린 쪽."""
    order = add_order({"shipment": {"as_log": log}})
    add_photo(order, "unlinked", "as")
    return [p["uploader_side"] for p in _order_row(client, order.id)["construction_photos"]]


def test_broken_entries_in_the_as_record_are_skipped(client, house) -> None:
    assert _unlinked_photo_sides(client, [["시험"], "메모", None]) == ["as_staff"]


def test_unlinked_photo_takes_the_writer_of_a_record_without_an_id(client, house) -> None:
    installer = add_user("inst_two", "시험기사이", "CONSTRUCTION")
    log = [{"type": "note", "by_id": installer.id, "text": "방문"}]
    assert _unlinked_photo_sides(client, log) == ["installer"]


def test_signature_without_a_signer_name_shows_an_empty_name(client, house) -> None:
    order = add_order()
    signed = add_photo(order, "signature_only")
    order.structured_data = {"construction": {"evidence": {"signature_att_id": signed.id}}}
    db_session.commit()
    assert _order_row(client, order.id)["signature"]["signed_by_name"] == ""


def test_ordinary_photo_is_never_shown_as_the_signature(client, house) -> None:
    order = add_order()
    plain = add_photo(order, "plain")
    order.structured_data = {"construction": {"evidence": {"signature_att_id": plain.id}}}
    db_session.commit()
    assert _order_row(client, order.id)["signature"] is None
