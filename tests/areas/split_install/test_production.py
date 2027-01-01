"""생산 작업 시트의 분할시공: 처음 여는 차수, 차수 단추, 도면 딱지, 공정 줄, 바뀐 도면 안내.

음성 대조: 시공일이 하루인 주문에는 아무것도 적지 않고, 도면이 제품과 이어지지 않은 주문에는 단추가 없다.
"""

from __future__ import annotations

import copy
import datetime
import re
from typing import Any

import pytest

import foms.services.split_install.rounds as rounds_module
import foms.services.split_install.view as view_module
from db import db_session
from foms.areas.production_base.service.production_sheet_view import build_production_sheet_view as new_view
from foms.services.production.lang import SWITCH_ENV
from foms.services.production_sheet_view import build_production_sheet_view as old_view
from models import ProductionPartMark, User
from tests.areas.split_install.scene import BAR, FIRST, FRIDGE, POWDER, SECOND, drawing, order_of, split_order
from tests.support.drawing_fix_transfer_seed import login, make_user

SHEET = "/erp/production/sheet"
PARTS = ("cut", "assemble", "inspect")
NOTE = "홈바장 도면은 제작 완료 뒤 12/24에 바뀌었습니다."


@pytest.fixture(autouse=True)
def in_between(monkeypatch: pytest.MonkeyPatch) -> None:
    """1차와 2차 사이의 날."""
    monkeypatch.setattr(view_module, "get_today_kst", lambda: datetime.date(2026, 12, 30))


@pytest.fixture
def page(client: Any) -> Any:
    login(client, make_user("정관리", team="CS", role="ADMIN"))

    def read(oid: int, day: str = "") -> str:
        res = client.get(f"{SHEET}/{oid}" + (f"?day={day}" if day else ""))
        assert res.status_code == 200
        return str(res.get_data(as_text=True))
    return read


def _plain(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


def _numbers(html: str) -> list[str]:
    return re.findall(r'data-foms-sheet-dwg-no="(\d+)"', html)


def _tabs(html: str) -> list[tuple[str, bool]]:
    return [(_plain(text), " is-on" in head) for head, text in re.findall(r'<a class="(foms-prod-page__day[^"]*)"[^>]*>(.*?)</a>', html)]


def _marks(html: str) -> list[str]:
    return [_plain(text) for text in re.findall(r'<span class="spl-t[^>]*>.*?</span>', html)]


def _caption(html: str) -> str:
    return _plain(re.search(r'<p class="foms-prod-page__cap"[^>]*>.*?</p>', html, re.S).group(0))


def _rows(html: str) -> list[str]:
    return [_plain(row) for row in re.findall(r'<div class="spl-r.*?</div>', html)]


def _steps(html: str) -> list[str]:
    return [_plain(text) for text in re.findall(r'<small class="fpp-note[^>]*>(.*?)</small>', html)]


def _count(html: str) -> str:
    return re.search(r"data-foms-sheet-steps-count>([^<]*)<", html).group(1)


def _makes(html: str) -> list[str]:
    return re.findall(r'<li class="foms-prod-page__item[^"]*"><span[^>]*>([^<]+)<', html)


def _finish(oid: int, *numbers: int, at: str = "2026-12-20T03:00:00") -> None:
    when = datetime.datetime.fromisoformat(at)
    db_session.add_all([ProductionPartMark(order_id=oid, part=part, drawing_key=drawing(oid, number), state="DONE", done_at=when, updated_at=when)
                        for number in numbers for part in PARTS])
    db_session.commit()


def _replace_bar(oid: int, when: str = "2026-12-24 01:00:00") -> None:
    """홈바장 도면을 새 그림으로 바꿔 보낸다."""
    order = order_of(oid)
    doc = copy.deepcopy(order.structured_data)
    before = copy.deepcopy(doc["drawing_current_files"])
    doc["drawing_current_files"][1]["key"] = f"orders/{oid}/drawing_wizard/exports/new.png"
    doc["drawing_transfer_history"].append({"action": "TRANSFER", "transferred_at": when, "files": [doc["drawing_current_files"][1]],
                                            "previous_current_files": before})
    order.structured_data = doc
    db_session.commit()


def test_it_opens_on_the_first_round_that_is_not_installed(page) -> None:
    oid = split_order(done=(BAR, POWDER))
    html = page(oid)
    assert _numbers(html) == ["1"] and _makes(html) == ["냉장고장"]
    assert _tabs(html) == [("1차 12/28 시공 끝", False), ("2차 1/6 시공 전", True), ("전체", False)]
    assert "시공 1/6 (수)" in html and '<span class="spl-b">분할 2차</span>' in html
    assert _caption(html).startswith("도면 1 / 3") and _caption(html).endswith("1/6 시공") and _marks(html) == ["1/6"]
    assert _rows(html) == ["1차 12/28 홈바장 · 파우더장 시공 끝", "2차 1/6 냉장고장 제작 중"]
    assert page(oid, SECOND) == html


def test_before_any_visit_it_opens_on_the_first_round(page) -> None:
    html = page(split_order())
    assert _numbers(html) == ["2", "3"] and _tabs(html)[0] == ("1차 12/28 시공 전", True)
    assert "분할 1차" in html and _rows(html)[0].endswith("제작 중")


def test_a_round_that_is_over_says_so(page) -> None:
    html = page(split_order(done=(BAR, POWDER)), FIRST)
    assert _numbers(html) == ["2", "3"] and _makes(html) == ["홈바장", "파우더장"]
    assert _caption(html).endswith("12/28 시공 끝") and 'class="spl-b is-done" data-foms-sheet-dwg-round' in html
    assert _marks(html) == ["시공 끝", "시공 끝"] and set(_steps(html)) == {"시공 끝"} and _count(html) == ""
    assert "시공 1/6 (수)" in html and "분할 2차" in html


def test_the_steps_count_only_the_round_on_the_screen(page) -> None:
    oid = split_order(done=(BAR, POWDER))
    _finish(oid, 1)
    html = page(oid)
    assert [line.split(" · ")[0] for line in _steps(html)] == ["1/1 완료"] * 3 and _count(html) == "3/3"
    assert _rows(html)[1] == "2차 1/6 냉장고장 제작 완료"
    everything = page(oid, "all")
    assert _numbers(everything) == ["1", "2", "3"] and _tabs(everything)[2] == ("전체", True)
    assert _marks(everything) == ["1/6", "시공 끝", "시공 끝"] and _makes(everything) == ["냉장고장", "홈바장", "파우더장"]
    assert _steps(everything) == ["냉장고장 완료 · 나머지 시공 끝"] * 3 and _count(everything) == ""


def test_a_drawing_changed_after_it_was_made_is_told(page) -> None:
    oid = split_order(done=(BAR, POWDER))
    _finish(oid, 1, 2, 3)
    assert NOTE not in page(oid, "all")
    _replace_bar(oid)
    assert NOTE in page(oid, FIRST) and NOTE in page(oid, "all")
    assert NOTE not in page(oid, SECOND)


def test_a_drawing_changed_before_it_was_made_is_not_told(page) -> None:
    oid = split_order(done=(BAR, POWDER))
    _finish(oid, 1, 2, 3, at="2026-12-26T03:00:00")
    _replace_bar(oid)
    assert "제작 완료 뒤" not in page(oid, "all")


def test_drawings_without_items_get_only_the_badge_and_the_rows(page) -> None:
    html = page(split_order(linked=False, done=(BAR, POWDER)))
    assert _tabs(html) == [] and _marks(html) == [] and _numbers(html) == ["1", "2", "3"]
    assert "분할 2차" in html and "시공 1/6 (수)" in html and len(_rows(html)) == 2
    assert re.search(r"data-foms-sheet-dwg-round hidden></span>", html)


def test_an_item_without_a_drawing_does_not_hold_the_round_open(page) -> None:
    html = page(split_order(done=(BAR, POWDER), hanger=True))
    assert _tabs(html)[0] == ("1차 12/28 시공 끝", False) and _numbers(html) == ["1"]
    assert not any("시스템행거" in row for row in _rows(html))


def test_an_outside_item_does_not_hold_the_round_open(page, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(rounds_module, "outsource_of", lambda _order: frozenset({POWDER}))
    assert _tabs(page(split_order(done=(BAR,))))[0] == ("1차 12/28 시공 끝", False)


def test_only_the_drawing_of_an_installed_item_is_marked_while_the_round_is_open(page) -> None:
    html = page(split_order(done=(BAR,)))
    assert _tabs(html)[0] == ("1차 12/28 시공 전", True) and _numbers(html) == ["2", "3"]
    assert _marks(html) == ["시공 끝", "12/28"] and "시공 끝" not in _steps(html)


def test_an_english_account_reads_it_in_english(client, monkeypatch) -> None:
    monkeypatch.setenv(SWITCH_ENV, "on")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", "all")
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    user = make_user("정관리", team="CS", role="ADMIN")
    db_session.get(User, user.id).production_lang = "en"
    db_session.commit()
    login(client, user)
    oid = split_order(done=(BAR, POWDER))
    _finish(oid, 1, 2, 3)
    _replace_bar(oid)
    html = client.get(f"{SHEET}/{oid}?day=all").get_data(as_text=True)
    words = [*(text for text, _on in _tabs(html)), *_marks(html), *_rows(html), *_steps(html), _caption(html),
             _plain(re.search(r'<p[^>]*data-foms-sheet-changed>.*?</p>', html).group(0))]
    left = {word for text in words for word in re.findall(r"[가-힣]+", text)}
    assert left == {"냉장고장", "홈바장", "파우더장"}, words


def test_an_order_installed_on_one_day_shows_nothing_new(page) -> None:
    html = page(split_order(days={}))
    assert not re.search(r"spl-|split-install|foms-prod-page__day\b|data-foms-sheet-dwg-round|분할", html)
    assert _numbers(html) == ["1", "2", "3"] and 'class="foms-prod-page__cap" data-foms-sheet-dwg-cap>도면 1 / 3' in html


@pytest.mark.parametrize("day", [None, FIRST, SECOND, "all"])
def test_both_copies_make_the_same_sheet(client, day) -> None:
    orders = [split_order(done=(BAR, POWDER)), split_order(), split_order(linked=False), split_order(days={}), split_order(done=(FRIDGE, BAR, POWDER))]
    _finish(orders[0], 1, 2)
    _replace_bar(orders[0])
    user = make_user("정관리", team="CS", role="ADMIN")
    for oid in orders:
        seen = [view(db_session, order_of(oid), user, full=True, day=day) for view in (old_view, new_view)]
        assert repr(seen[0]) == repr(seen[1])
