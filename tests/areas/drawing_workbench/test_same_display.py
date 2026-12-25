"""작업판 줄의 그림 주소와 따로 올라온 파일 목록이 옛것과 같은지 견준다."""

from __future__ import annotations

from datetime import datetime
from types import SimpleNamespace
from typing import Any

import pytest

import foms.services.drawing_workbench_display as old
from db import db_session
from models import Order, User
from tests.areas.drawing_workbench.board_sides import attach, changed_order, same

import foms.areas.drawing_workbench.service.display as new  # isort: skip

VIEW, DOWN = "/api/files/view/", "/api/files/download/"
SAVED = {"view_url": "https://바깥.example/a", "download_url": "https://바깥.example/b"}


@pytest.fixture(autouse=True)
def _app(client: Any) -> None:
    """DB 를 쓸 수 있게 앱을 띄운다."""


def _images(order_id: int, files: list[Any], *, shown: bool = True) -> tuple[list[dict[str, Any]], int]:
    """그림 목록과 읽은 횟수."""
    rows, steps = same(*[lambda code=code: code.resolve_row_image_list(order_id, files, db_session, mobile_v2_active=shown)
                         for code in (old, new)])
    assert old.pick_row_thumbnail_url(rows) == new.pick_row_thumbnail_url(rows)
    return rows, len(steps)


def test_nothing_is_read_when_not_needed() -> None:
    png = {"key": "orders/1/drawing/a.png"}
    assert _images(1, [png], shown=False) == ([], 0)
    assert _images(1, []) == ([], 0)
    assert _images(1, ["글자", None, {}, {"key": "  "}, {"filename": "a.png"}, {"key": "orders/1/a.pdf"}]) == ([], 0)
    assert old.resolve_row_image_list(1, [png], None) == new.resolve_row_image_list(1, [png], None) == []


def test_saved_urls_are_replaced_without_reading() -> None:
    key = "orders/1/drawing/a.png"
    rows, reads = _images(1, [{"key": f" {key} ", "filename": " 평면.png ", **SAVED}, {"key": key, "name": "이름.JPG", **SAVED}])
    assert reads == 0
    assert [row["filename"] for row in rows] == ["평면.png", "이름.JPG"]
    assert (rows[0]["view_url"], rows[0]["download_url"]) == (VIEW + key, DOWN + key)
    assert list(rows[0]) == ["key", "filename", "view_url", "download_url", "thumb_url", "mid_url"]


@pytest.mark.parametrize("ending", [".jpg", ".JPEG", ".png", ".webp", ".gif", ".bmp", ".heic", ".pdf", "png", ""])
def test_what_counts_as_a_picture(ending: str) -> None:
    """이름을 먼저 보고, 이름이 없으면 저장 key 의 끝으로 그림인지 가린다."""
    key = "orders/1/drawing/a" + ending
    picture = ending not in (".heic", ".pdf", "png", "")
    for file in ({"key": key}, {"key": key, "filename": "", "name": ""}, {"key": "orders/1/b", "name": f" 평면{ending} "},
                 {"key": "orders/1/b.png", "filename": f"평면{ending}", "name": "평면.png"}):
        rows, _ = _images(1, [{**SAVED, **file}])
        assert len(rows) == picture
    if picture:
        assert _images(1, [{"key": key}])[0][0]["filename"] == "a" + ending


def test_blank_saved_url_is_a_missing_url() -> None:
    file = {"key": "orders/1/drawing/a.png"}
    assert _images(1, [{**file, "view_url": "  "}])[1] == 1
    assert _images(1, [{**file, "view_url": "/주소"}])[1] == 0


def test_pictures_as_picked_from_the_document() -> None:
    """부르는 쪽이 주소를 채우기 전의 값도 같다."""
    files = [{"key": " orders/1/a.png ", "view_url": " /보기 ", "download_url": " /받기 "}, {"key": "orders/1/b.png"}]
    assert new._collect_image_entries(files) == old._collect_image_entries(files)
    assert new._is_image_file({}) is old._is_image_file({}) is False


def test_saved_thumbnail_is_used_only_when_no_small_picture() -> None:
    """작은 그림을 만들 수 없는 옛 key 만 저장된 썸네일을 쓴다. 다른 주문의 첨부는 쓰지 않는다."""
    mine, other = changed_order(), changed_order()
    base = f"orders/{mine}/drawing/"
    attach(mine, base + "a.png", thumb="작은/a.png")
    attach(mine, base + "b", thumb=" 작은/b.png ")
    attach(mine, base + "c", thumb="  ")
    attach(mine, base + "d")
    attach(other, base + "e", thumb="작은/e.png")
    files = [{"key": base + name, "filename": f"{name[0]}.png"} for name in ("a.png", "b", "c", "d", "e", "f")]
    rows, reads = _images(mine, files)
    assert reads == 1
    shown = {row["key"].removeprefix(base): row for row in rows}
    assert [name for name, row in shown.items() if "thumb_url" in row] == ["a.png", "b"]
    assert "작은" not in shown["a.png"]["thumb_url"] and shown["a.png"]["mid_url"]
    assert shown["b"]["thumb_url"] == VIEW + "작은/b.png" and shown["b"]["mid_url"] is None


def test_one_missing_url_reads_every_picture_once() -> None:
    number = changed_order()
    keys = [f"orders/{number}/drawing/{name}" for name in ("a", "b")]
    for key in keys:
        attach(number, key, thumb=key + "_작은")
    rows, reads = _images(number, [{"key": keys[0], "filename": "a.png", **SAVED}, {"key": keys[1], "filename": "b.png"}])
    assert reads == 1 and all("_작은" in row["thumb_url"] for row in rows)


# ---- 도면 칸에 따로 올라온 파일 -----------------------------------------------------------------------------
def _strays(order_id: int, who: Any) -> tuple[list[dict[str, Any]], int]:
    def run(code: Any) -> Any:
        row = db_session.get(Order, order_id)
        return code.build_stray_drawing_files(db_session, row, row.structured_data, db_session.get(User, who.id) if who else None)

    rows, steps = same(lambda: run(old), lambda: run(new))
    return rows, len(steps)


def _confirmed(**more: Any) -> int:
    """확정 도면이 한 장 있는 주문."""
    file = {"key": "orders/1/drawing/최종.png", "filename": "최종.png"}
    return changed_order(drawing_status="CONFIRMED", drawing_current_files=[file], **more)


def test_stray_files(staff: Any) -> None:
    number = _confirmed()
    base = f"orders/{number}/drawing/"
    when = datetime(2026, 3, 9, 16, 30)
    attach(number, base + "x.png", thumb="작은/x.png", user_id=staff.other.id, created_at=when)
    attach(number, base + "y.pdf", filename="", user_id=staff.sales.id, created_at=datetime(2026, 3, 8))
    attach(number, base + "z.heic", created_at=datetime(2026, 3, 7))
    attach(number, base + "w", filename="w.png", created_at=datetime(2026, 3, 6))
    attach(number, base + "v", filename="v", thumb="작은/v.png", created_at=datetime(2026, 3, 5))
    rows, _ = _strays(number, staff.me)
    assert [row["filename"] for row in rows] == ["x.png", "y.pdf", "z.heic", "w.png", "v"]
    assert [row["uploader"] for row in rows] == ["김철수", "이영희", "-", "-", "-"]
    assert rows[0]["uploaded_at"] == "03/10 01:30"
    assert [row["is_image"] for row in rows] == [True, False, False, True, False]
    assert [bool(row["thumb_url"]) for row in rows] == [True, False, False, True, True]
    assert all(row["can_delete"] for row in rows)
    assert [row["can_delete"] for row in _strays(number, None)[0]] == [False] * 5
    assert [row["can_delete"] for row in _strays(number, staff.sales)[0]] == [False, True, False, False, False]


def test_names_are_not_read_without_uploaders(staff: Any) -> None:
    unknown, known = _confirmed(), _confirmed()
    attach(unknown, "a.png")
    attach(known, "a.png", user_id=staff.other.id)
    assert _strays(known, None)[1] == _strays(unknown, None)[1] + 1


@pytest.mark.parametrize("pieces", [{}, {"drawing_status": "TRANSFERRED"}, {"drawing_current_files": "깨진 글"}])
def test_no_stray_files_without_a_confirmed_drawing(staff: Any, pieces: dict[str, Any]) -> None:
    number = changed_order(**pieces)
    attach(number, "a.png")
    assert _strays(number, staff.me)[0] == []


def test_no_stray_files_when_none_were_uploaded(staff: Any) -> None:
    assert _strays(_confirmed(), staff.me)[0] == []


def test_stray_rows_with_blank_values(monkeypatch: pytest.MonkeyPatch) -> None:
    """DB 에 빈 값이 남은 첨부. 저장 key · 이름 · 올린 때가 없어도 카드 한 줄이 나온다."""
    blank = {"storage_key": None, "thumbnail_key": None, "filename": None, "user_id": None, "created_at": None}
    changes = [{}, {"filename": "a.png"}, {"storage_key": " 도면/둘/a.bin ", "thumbnail_key": " 작은/a.png "},
               {"storage_key": "도면/둘/a.png"}, {"thumbnail_key": "작은/b.png"}]
    rows = [SimpleNamespace(id=number, **{**blank, **change}) for number, change in enumerate(changes)]
    order = SimpleNamespace(id=1)
    for code in (old, new):
        monkeypatch.setattr(code, "stray_drawing_rows", lambda *asked: rows)
        monkeypatch.setattr(code, "can_delete_order_attachment", lambda *asked: True)
    for user in (None, SimpleNamespace(id=1)):
        shown = new.build_stray_drawing_files(None, order, {}, user)
        assert shown == old.build_stray_drawing_files(None, order, {}, user)
        assert {row["can_delete"] for row in shown} == {user is not None}
    assert [row["filename"] for row in shown] == ["-", "a.png", "a.bin", "a.png", "-"]
    assert (shown[1]["view_url"], shown[1]["thumb_url"], shown[1]["uploaded_at"]) == ("", "", "-")


def test_card_picture_without_any_url() -> None:
    for picture in ({}, {"thumb_url": "", "view_url": ""}):
        assert old.pick_row_thumbnail_url([picture]) is new.pick_row_thumbnail_url([picture]) is None
