"""출고 설정 화면의 HTML 이 옛 화면과 같고, 싣는 파일은 정해 둔 것만 바뀌었는지 본다."""

from __future__ import annotations

import pytest

from foms.services.erp_shipment_settings import DEFAULT_ORDERER_OPTIONS, ERP_SHIPMENT_SETTINGS_KEY
from tests.areas.ship_setup.plain_page import loaded, page_answer
from tests.areas.ship_setup.seeds import MANAGER, SAVED, SHIPPER, add_setting
from tests.areas.shipment import switch_pair
from tests.areas.shipment.switch_pair import Call, Person

PAGE = "/erp/shipment-settings"
PIECE_PAGE = f"{PAGE}?foms_shell=fragment"
WHOLE = {"X-Requested-With": ""}
PIECE = {"X-FOMS-ERP-SHELL": "1"}
SELLER = Person("가짜영업", team="SALES")

FULL = {
    **SAVED,
    "drawing_managers": [
        {"name": "홍길동", "english_name": "HONG", "phone": "000-1111"}, {"name": "<b>\"가짜\" & '이름'</b>"},
    ],
    "measurement_managers": [{"name": "김철수", "phone": "000-2222", "sort_order": 0}, {"name": "이영희"}],
    "site_extra": ["사다리차", {"text": "가짜 주소"}, {"다른 칸": 1}, 7],
    "construction_workers": [
        {"name": "홍길동", "capacity": 0, "off_dates": ["2026-12-27", "2026-12-28"], "phone": "000-3333"},
        {"name": "김철수", "capacity": None, "off_dates": None}, "이영희",
    ],
    "separate_installers": [{"name": "가짜협력", "kind": "partner"}, {"name": "가짜외주", "kind": "outsource"}],
    "as_technicians": ["홍길동", "김철수"],
    "orderer_options": ["가짜발주사", "<둘째>"],
}
OLD_SHAPE = {
    "construction_time": ["오전"], "drawing_manager": ["홍길동"], "drawing_manager_en": {"홍길동": "HONG"},
    "measurement_manager": ["김철수"], "construction_workers": ["이영희"], "site_extra": "글자 하나",
}
EMPTY = {key: [] for key in (*SAVED, "orderer_options")}


@pytest.mark.parametrize("who", [SHIPPER, MANAGER, SELLER])
@pytest.mark.parametrize("saved", [FULL, OLD_SHAPE, EMPTY, {}, None], ids=["가득", "옛 꼴", "빈 목록", "빈 설정", "저장 전"])
def test_화면_글이_옛것과_같다(pair, saved, who) -> None:
    def seed() -> None:
        if saved is not None:
            add_setting(ERP_SHIPMENT_SETTINGS_KEY, saved)

    whole, piece = pair(seed, [Call(who, "GET", PAGE, headers=WHOLE), Call(who, "GET", PIECE_PAGE, headers=PIECE)])
    assert whole[0] == piece[0] == 200
    assert "<html" in whole[1] and "<html" not in piece[1]
    assert ("data-ol-add" in piece[1]) is (who is SELLER)
    assert f"({' · '.join(DEFAULT_ORDERER_OPTIONS)})" in piece[1]


def test_적은_값이_화면에_나온다(pair) -> None:
    [(_, page)] = pair(lambda: add_setting(ERP_SHIPMENT_SETTINGS_KEY, FULL), [Call(SHIPPER, "GET", PIECE_PAGE, headers=PIECE)])
    assert 'data-settings-version="3"' in page
    for value in ("HONG", "000-2222", "가짜 주소", "2026-12-27, 2026-12-28", "가짜외주", "&lt;둘째&gt;"):
        assert f'value="{value}"' in page
    assert "<b>\"가짜\"" not in page


@pytest.mark.parametrize("path, headers", [(PAGE, WHOLE), (PIECE_PAGE, PIECE)], ids=["통째", "조각"])
def test_싣는_파일은_정해_둔_것만_바뀐다(pair, monkeypatch, path, headers) -> None:
    pages: list[str] = []

    def keep(response):
        pages.append(response.get_data(as_text=True))
        return page_answer(response)

    monkeypatch.setattr(switch_pair, "answer", keep)
    pair(lambda: None, [Call(SHIPPER, "GET", path, headers=headers)])
    old, new = (loaded(page) for page in pages)
    mine = '<script src="/static/dist/ship-setup.js" defer></script>'
    calendar = '<link rel="stylesheet" href="/static/css/components/foms-shipment-worker-calendar.css">'
    assert calendar in old
    expected = [tag.replace("css/components/foms-shipment-worker-calendar", "dist/ship-setup") for tag in old
                if "orderer-logos.js" not in tag and "collectSettings" not in tag]
    assert len(expected) == len(old) - 2
    assert new.count(mine) == 1
    assert [tag for tag in new if tag != mine] == expected
    assert "dayoff-admin-views.js" in new[new.index(mine) + 1]
