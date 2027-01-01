"""휴대폰 출고의 분할시공: 목록 배지와 사진 장수, 세부 창의 변경 줄 · 차수 줄 · 접어 둔 사진과 도면.

시험마다 옛 코드와 새 코드로 한 번씩 돈다. 음성 대조: 시공일이 하루인 주문, AS 방문 줄, 제품과 이어지지 않은 도면.
"""

from __future__ import annotations

import datetime
import re
from types import SimpleNamespace
from typing import Any

import pytest

import foms.areas.split_install.service.view as view_module
from db import db_session
from foms.areas.ship_board.service import phone_split as new_split
from foms.areas.split_install.service.view import split_install
from foms.services.shipment import phone_split as old_split
from models import OrderAttachment, OrderEvent, OrderScheduleDate
from tests.areas.split_install.scene import BAR, FIRST, FRIDGE, POWDER, SECOND, drawing, inspect_photo, order_of, split_order
from tests.support.dashboard_cache_reset import reset_dashboard_cache  # noqa: F401 (저절로 도는 준비)
from tests.support.drawing_fix_transfer_seed import login, make_user

LIST = "/erp/shipment"
NEW_AREAS = "ship_board,ship_assign,production_base"
SHELL = {"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) Mobile/15E148"}
WORKERS = {"construction_workers": ["박기사"], "item_workers": {FRIDGE: ["박기사"], BAR: ["이기사"], POWDER: ["이기사"]}}


@pytest.fixture(autouse=True, params=["", NEW_AREAS], ids=["old", "new"])
def side(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    """옛 코드나 새 코드로 가게 하고, 오늘은 1차와 2차 사이로 둔다."""
    monkeypatch.setenv("FOMS_NEW_AREAS", request.param)
    monkeypatch.setattr(view_module, "get_today_kst", lambda: datetime.date(2026, 12, 30))


@pytest.fixture
def page(client: Any, monkeypatch: pytest.MonkeyPatch) -> Any:
    def enter(name: str = "정관리", team: str = "CS", role: str = "ADMIN") -> Any:
        user = make_user(name, team=team, role=role)
        monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
        monkeypatch.setenv("FOMS_V3_SHELL_COHORT", str(user.id))
        login(client, user)

        def read(url: str) -> str:
            res = client.get(url, headers=SHELL)
            assert res.status_code == 200, url
            return str(res.get_data(as_text=True))
        return read
    return enter


def _seed(*, dates: tuple[str, ...] = (FIRST, SECOND), **extra: Any) -> int:
    """출고 달력과 도면 첨부까지 있는 주문."""
    oid = split_order("CONSTRUCTION", **{"shipment": WORKERS, **extra})
    db_session.add_all([OrderScheduleDate(order_id=oid, kind="construction", date=day, source="beta_schedule") for day in dates])
    db_session.add_all([OrderAttachment(order_id=oid, filename=f"s{n}.png", file_type="image", category="drawing",
                                        storage_key=drawing(oid, n), file_size=1) for n in (1, 2, 3)])
    db_session.commit()
    return oid


def _moved(oid: int, before: str, after: str) -> None:
    db_session.add(OrderEvent(order_id=oid, event_type="CONSTRUCTION_DATE_CHANGED", payload={"from": before, "to": after}))
    db_session.commit()


def _sheet(oid: int, day: str = SECOND, part: str = "") -> str:
    return f"{LIST}/tablet-sheet/{oid}?face=phone&date={day}" + (f"&part={part}" if part else "")


def _plain(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


def _row(html: str, oid: int) -> str:
    return re.search(rf'<button[^>]*data-ship-ph-row="{oid}".*?</button>', html, re.S).group(0)


def _badges(html: str) -> list[str]:
    return [_plain(text) for text in re.findall(r'<span class="spl-b[^>]*>.*?</span>', html, re.S)]


def _rows(html: str) -> list[str]:
    return [_plain(text) for text in re.findall(r'<div class="spl-r.*?</div>', html, re.S)]


def _marks(html: str) -> list[str]:
    return [_plain(text) for text in re.findall(r'<span class="spl-t[^>]*>.*?</span>', html, re.S)]


def _more(html: str) -> list[str]:
    return [_plain(text) for text in re.findall(r'<button[^>]*spl-more.*?</button>', html, re.S)]


def _photo_numbers(html: str) -> list[str]:
    return re.findall(r'data-insp-at="(\d+)"', html)


def _folded(html: str, box: str) -> str:
    """접어 둔 상자부터 뒤쪽."""
    return html[html.index(f'id="{box}" hidden'):]


# 목록
def test_list_row_says_which_round_right_after_the_balance_badge(page: Any) -> None:
    oid = _seed(payment={"balance_confirmed": True})
    read = page()
    row = _row(read(f"{LIST}?date={SECOND}"), oid)
    assert _badges(row) == ["분할 2차"]
    assert row.index("잔금 완료") < row.index("spl-b") < row.index("ship-ph-row__pr")
    assert _badges(_row(read(f"{LIST}?date={FIRST}"), oid)) == ["분할 1차"]


def test_list_counts_only_the_photos_of_this_round(page: Any) -> None:
    oid = _seed()
    inspect_photo(oid, 2, "bar1")
    inspect_photo(oid, 3, "powder1")
    read = page()
    assert "검수 사진" not in _row(read(f"{LIST}?date={SECOND}"), oid)
    assert 'aria-label="검수 사진 2장"' in _row(read(f"{LIST}?date={FIRST}"), oid)
    inspect_photo(oid, 1, "fridge1")
    assert 'aria-label="검수 사진 1장"' in _row(read(f"{LIST}?date={SECOND}"), oid)


def test_one_day_order_has_nothing_about_rounds(page: Any) -> None:
    oid = _seed(dates=(FIRST,), days={})
    inspect_photo(oid, 1, "fridge1")
    inspect_photo(oid, 2, "bar1")
    _moved(oid, "2026-12-26", FIRST)
    read = page()
    listed, sheet = read(f"{LIST}?date={FIRST}"), read(_sheet(oid, FIRST))
    drawings = read(_sheet(oid, FIRST, "drawings"))
    assert 'aria-label="검수 사진 2장"' in _row(listed, oid)
    assert "split-install" not in listed
    for html in (_row(listed, oid), sheet, drawings):
        assert "spl-" not in html and "ship-ph-fig" not in html
    assert "공장 검수 사진 2장" in sheet and "도면 3장" in sheet
    assert drawings.count("<img") == 3


def test_split_files_are_loaded_only_when_a_split_order_is_listed(page: Any) -> None:
    _seed()
    read = page()
    html = read(f"{LIST}?date={SECOND}")
    assert "split-install.css" in html and "split-install.js" in html
    assert "split-install" not in read(f"{LIST}?date=2027-01-20")


# 세부 창
def test_sheet_shows_the_rounds_under_the_change_line(page: Any) -> None:
    oid = _seed(done=(BAR, POWDER))
    _moved(oid, FIRST, f"{FIRST},{SECOND}")
    sheet = page()(_sheet(oid))
    assert _badges(sheet) == ["분할 2차"]
    assert _rows(sheet) == ["1차 12/28 홈바장 · 파우더장 시공 끝", "2차 1/6 냉장고장 이번 출고"]
    change = sheet[sheet.index("ship-ph-sheet__change"):sheet.index('class="spl-r')]
    assert "냉장고장 시공일" in _plain(change) and "12/28 → 1/6" in _plain(change)


def test_sheet_folds_photos_and_keeps_numbers_going(page: Any) -> None:
    oid = _seed()
    inspect_photo(oid, 1, "fridge1")
    inspect_photo(oid, 2, "bar1")
    inspect_photo(oid, 3, "powder1")
    sheet = page()(_sheet(oid))
    assert "공장 검수 사진 1장" in sheet
    assert _more(sheet) == ["1차 제품 사진 2장 보기"]
    assert _photo_numbers(sheet) == ["0", "1", "2"]
    assert _photo_numbers(_folded(sheet, f"ship-insp-aside-{oid}")) == ["1", "2"]


def test_sheet_says_this_round_has_no_photo_yet(page: Any) -> None:
    oid = _seed()
    inspect_photo(oid, 2, "bar1")
    sheet = page()(_sheet(oid))
    assert "냉장고장 검수 사진은 아직 없습니다." in sheet
    assert "공장 검수 사진</div>" in sheet
    assert _more(sheet) == ["1차 제품 사진 1장 보기"]


def test_drawings_of_the_other_round_are_folded(page: Any) -> None:
    oid = _seed(done=(BAR,))
    read = page()
    assert "도면 1장</button>" in read(_sheet(oid))
    drawings = read(_sheet(oid, part="drawings"))
    folded = _folded(drawings, f"ship-drawings-aside-{oid}")
    assert _more(drawings) == ["1차 도면 2장 보기"]
    assert _marks(drawings)[0] == "이번 시공"
    assert sorted(_marks(folded)) == ["12/28", "시공 끝"]  # 홈바장만 끝났다
    assert drawing(oid, 1).rsplit("/", 1)[1] not in folded


def test_unlinked_drawings_stay_open_without_a_mark(page: Any) -> None:
    oid = _seed(linked=False)
    read = page()
    drawings = read(_sheet(oid, part="drawings"))
    assert "도면 3장</button>" in read(_sheet(oid))
    assert drawings.count("<img") == 3
    assert _marks(drawings) == _more(drawings) == []


def test_as_visit_row_is_not_a_round(page: Any) -> None:
    """2차와 같은 날이라도 그 줄이 AS 방문이면 차수를 적지 않는다."""
    oid = _seed(workflow={"stage": "COMPLETED"}, schedule={"construction": {"date": FIRST}, "as_visit": {"date": SECOND, "type": "AS"}})
    order = order_of(oid)
    order.status, order.erp_stage_code = "AS_RECEIVED", "COMPLETED"
    db_session.add(OrderScheduleDate(order_id=oid, kind="as_visit", date=SECOND, source="beta_schedule"))
    db_session.commit()
    read = page()
    row, sheet = _row(read(f"{LIST}?date={SECOND}"), oid), read(_sheet(oid))
    assert "AS 방문" in row and "AS 방문" in sheet
    assert "spl-" not in row and "spl-" not in sheet and "spl-" not in read(_sheet(oid, part="drawings"))


def test_installer_sees_the_other_round_folded_and_no_office_notice(page: Any) -> None:
    oid = _seed(hanger=True)
    inspect_photo(oid, 2, "bar1")
    office = page()(_sheet(oid))
    read = page("박기사", "CONSTRUCTION", "STAFF")
    sheet, drawings = read(_sheet(oid)), read(_sheet(oid, part="drawings"))
    assert "완료 확인 전" in office and "완료 확인 전" not in sheet
    assert _more(sheet) == ["1차 제품 사진 1장 보기"]
    assert "도면 1장</button>" in sheet
    assert drawings.count("<img") == 3 and _more(drawings) == ["1차 도면 2장 보기"]


# 변경 줄 고르기
@pytest.mark.parametrize("module", [old_split, new_split], ids=["services", "area"])
@pytest.mark.parametrize(("alerts", "expected"), [
    ([("12/28", "12/28, 1/6")], ("12/28", "1/6")),
    ([("12/26", "12/28"), ("12/28", "1/5"), ("1/5", "1/6")], ("1/5", "1/6")),
    ([("12/28", "12/28, 1/6"), ("12/28, 1/6", "12/27, 1/6")], ("12/28", "1/6")),
    ([("12/26", "12/28")], None),
    ([("12/24, 12/26 외 2", "1/6")], None),
    ([], None),
])
def test_change_line_picks_the_change_that_made_this_day(app: Any, module: Any, alerts: list[tuple[str, str]], expected: Any) -> None:
    split = split_install(order_of(split_order()), SECOND, "이번 출고", is_office=True)
    found = module.round_change([{"from_md": before, "to_md": after} for before, after in alerts], split)
    assert found == (expected and {"label": "냉장고장 시공일", "from_md": expected[0], "to_md": expected[1]})
    assert module.round_change([{"from_md": "12/28", "to_md": "1/6"}], None) is None


@pytest.mark.parametrize("module", [old_split, new_split], ids=["services", "area"])
def test_unknown_day_is_not_split(module: Any) -> None:
    assert module.sheet_split(SimpleNamespace(structured_data={}), "", is_office=True) is None
