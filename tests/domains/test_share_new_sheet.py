"""도면 합본 사진과 계약서 금액 요약: 옛 함수와 새 함수에 같은 값을 넣어 견준다."""

from __future__ import annotations

import io

import pytest
from PIL import Image

import foms.api.share as old_share
import foms.areas.share.schemas.history as new_shape
import foms.areas.share.schemas.token as new_token
import foms.areas.share.service.sheet as new_sheet
import foms.services.order_share as old_token
import foms.services.order_share_history as old_shape

SHEETS = [old_share, new_sheet]
MONEY = ("items_subtotal", "shipping_price", "deposit_amount", "balance_amount")


def _png(mode, size, color, fmt="PNG", **extra):
    kept = io.BytesIO()
    Image.new(mode, size, color).save(kept, format=fmt, **extra)
    return kept.getvalue()


def _picture(sheet, blobs):
    made, message = sheet._compose_drawing_sheet(blobs, share_id=1)
    assert message is None
    with Image.open(io.BytesIO(made)) as opened:
        return opened.size, opened.mode, opened.tobytes()


@pytest.mark.parametrize("blobs", [
    [_png("RGB", (40, 20), (200, 10, 10))],
    [_png("RGBA", (40, 20), (0, 0, 0, 0)), _png("RGB", (20, 20), (10, 10, 200))],
    [_png("LA", (30, 10), (0, 0)), _png("L", (30, 10), 90)],
    [_png("P", (30, 10), 0, transparency=0), _png("P", (30, 10), 0)],
    [_png("RGB", (30, 500), (1, 2, 3), "JPEG"), _png("RGB", (300, 1), (1, 2, 3))],
])
def test_the_joined_picture_is_the_same(blobs):
    assert _picture(new_sheet, blobs) == _picture(old_share, blobs)


@pytest.mark.parametrize("sheet", SHEETS)
def test_transparent_drawing_is_white_and_pages_are_stacked(sheet):
    size, mode, _ = _picture(sheet, [_png("RGBA", (40, 20), (0, 0, 0, 0)), _png("RGB", (20, 20), (10, 10, 200))])
    assert (size, mode) == ((40, 20 + sheet._SHEET_GAP + 40), "RGB")
    made, _ = sheet._compose_drawing_sheet([_png("RGBA", (40, 20), (0, 0, 0, 0))], share_id=1)
    with Image.open(io.BytesIO(made)) as opened:
        assert opened.getpixel((5, 5)) == (255, 255, 255)


@pytest.mark.parametrize("sizes", [
    [(100, 50)],
    [(9000, 10), (10, 9000)],
    [(4000, 4000)],
    [(4000, 4001)],
    [(2000, 3000), (1000, 9000), (333, 777)],
    [(1000, 16000)],
    [(1000, 16001)],
    [(1, 20_000_000)],
    [(3, 16_000_000), (2, 5)],
    [(7, 9_999_999)] * 5,
    [(10, 10)] * 300,
])
def test_the_plan_is_the_same(sizes):
    plan = new_sheet._sheet_plan(sizes, share_id=1)
    assert plan == old_share._sheet_plan(sizes, share_id=1)
    width, _heights, total = plan
    assert width is None or width * total <= 16_000_000


@pytest.mark.parametrize("sheet", SHEETS)
def test_a_broken_picture_makes_no_sheet(sheet):
    made, message = sheet._compose_drawing_sheet([_png("RGB", (4, 4), 0), b"not a picture"], share_id=1)
    assert made is None and message


def test_sheet_limits_are_the_same():
    for name in ("_SHEET_MAX_WIDTH", "_SHEET_GAP", "_SHEET_MAX_PIXELS", "_SHEET_WAIT_SECONDS",
                 "_MSG_SHEET_PARTIAL", "_MSG_SHEET_TOO_LARGE"):
        assert getattr(new_sheet, name) == getattr(old_share, name), name


@pytest.mark.parametrize("snapshot", [
    None, [], "글", {}, {"items": "글"}, {"items": [1, 2]},
    {"issued_date": "2026-12-16", "items": [{}], **{name: 1000 + at for at, name in enumerate(MONEY)}},
    {name: None for name in MONEY}, {name: "7" for name in MONEY},
])
def test_the_money_summary_is_the_same(snapshot):
    kept = new_shape.summarize(snapshot)
    assert kept == old_shape.summarize(snapshot)
    if not isinstance(snapshot, dict) or not snapshot:
        assert kept == {"issued_date": "", "items_count": 0, **dict.fromkeys(MONEY, 0)}


def test_numbers_that_must_not_drift():
    assert new_shape.LIST_LIMIT == old_shape.LIST_LIMIT
    assert new_token.DEFAULT_TOKEN_DAYS == old_token._DEFAULT_TOKEN_DAYS
    assert new_token.SNAPSHOT_MAX_BYTES == old_token.SNAPSHOT_MAX_BYTES
