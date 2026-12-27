"""입력 창 왼쪽 도면 목록 설명 — 제품 + 폭(시안 탭 ① .ds). 도면이 묶인 품목 → 주문 제품 요약 → 없음(파일 이름) 순서."""

from tests.support.production_materials_paths import PATHS

sheet_labels = PATHS.get("sheet_labels")


U1, U2 = "11111111-1111-4111-8111-111111111111", "22222222-2222-4222-8222-222222222222"


def _item(name, width=None, uid=None):
    item = {"product_name": name}
    if width:
        item["spec_width"] = width
    if uid:
        item["uid"] = uid
    return item


def test_one_item_order_gives_every_sheet_the_product_and_width():
    sd = {"items": [_item("슬라이딩 붙박이장", "1800")]}
    assert sheet_labels(sd, [{"key": "a"}, {"key": "b"}]) == ["슬라이딩 붙박이장 W1800"] * 2


def test_sheet_tied_to_an_item_uses_that_item_not_the_order_summary():
    sd = {"items": [_item("슬라이딩 붙박이장", "1800", U1), _item("상부장", "3600", U2)]}
    got = sheet_labels(sd, [{"key": "a", "item_uids": [U2]}, {"key": "b", "item_uids": [U1]}, {"key": "c"}])
    assert got == ["상부장 W3600", "슬라이딩 붙박이장 W1800", "슬라이딩 붙박이장, 상부장"]


def test_width_comes_from_spec_rows_and_a_missing_width_is_left_out():
    sd = {"items": [{"product_name": "몰딩", "spec_rows": [{"spec_width": "2400", "spec_depth": "30"}]}]}
    assert sheet_labels(sd, [{"key": "a"}]) == ["몰딩 W2400"]
    assert sheet_labels({"items": [_item("걸레받이")]}, [{"key": "a"}]) == ["걸레받이"]


def test_no_items_gives_none_so_the_screen_shows_the_file_name():
    assert sheet_labels({}, [{"key": "a"}]) == [None]
    assert sheet_labels(None, [{"key": "a"}, {"key": "b"}]) == [None, None]
