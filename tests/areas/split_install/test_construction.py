"""휴대폰 시공 화면의 분할시공: 카드 배지와 차수 줄, 도면, 마친 날의 카드, 미리 연 카드.

화면마다 옛 코드와 새 코드로 열어 그린 글이 같은지도 함께 본다.
음성 대조: 시공일이 하루인 주문에는 배지 · 차수 줄 · 스타일을 싣지 않고 단추 글도 그대로다.
"""

from __future__ import annotations

import datetime
import re
import uuid
from collections.abc import Callable, Iterator
from typing import Any, Optional

import pytest
import time_machine

from db import db_session
from models import Order, OrderConstructionAttempt
from tests.areas.split_install.scene import BAR, FIRST, FRIDGE, HANGER, POWDER, SECOND, drawing, inspect_photo, order_of, split_order
from tests.support.drawing_fix_transfer_seed import login, make_user
from tests.support.production_factory_seed import set_cookies
from tests.support.query_count import count_queries
from tools.qa.fixtures import construction as fixture

CREW = "홍기사"
PHONE = {"foms_ptr": "coarse", "foms_vw": "narrow", "foms_scr": "844"}
SHIP = {"construction_workers": [CREW]}
STARTED = {"stage": "PRODUCTION", "updated_at": f"{FIRST}T01:00:00", "note": "시공 시작"}
CLOSED = {"stage": "PRODUCTION", "updated_at": f"{FIRST}T08:00:00", "note": "부분 시공 끝 (홈바장 · 파우더장) — 남은 시공 1/6"}
Look = Callable[..., str]


@pytest.fixture
def clock() -> Iterator[Callable[[str], None]]:
    """화면을 여는 날을 정한다."""
    running: list[Any] = []

    def go(day: str) -> None:
        for one in running:
            one.stop()
        running[:] = [time_machine.travel(datetime.datetime.fromisoformat(f"{day}T14:00:00+09:00"), tick=False)]
        running[0].start()
    yield go
    for one in running:
        one.stop()


@pytest.fixture
def look(client: Any, monkeypatch: pytest.MonkeyPatch, clock: Callable[[str], None]) -> Look:
    """``who`` 가 ``today`` 에 휴대폰으로 연 시공 화면. 옛 코드와 새 코드가 그린 몸통이 같아야 한다."""
    people = {"crew": make_user(CREW, team="CONSTRUCTION"), "office": make_user("정관리", team="CS", role="ADMIN")}
    for name, value in fixture.ENV.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setenv("FOMS_NEW_AREAS_PARTIAL", "1")

    def body(html: str) -> str:
        found = re.search(r'<section class="foms-shell-body foms-mobile-v2-dashboard erp-construction-mobile-v2".*', html, re.S)
        assert found
        return found.group(0).split("foms-shell-fab")[0].split("foms-packing-sheet")[0].split('<div class="modal')[0]

    def read(who: str, *, today: str, day: str = "", oid: Optional[int] = None) -> str:
        clock(today)
        set_cookies(client, PHONE)
        login(client, people[who])
        query = f"date={day or today}" + (f"&focus_order={oid}" if oid else "")
        seen = []
        for areas in ("", "construction_home"):
            monkeypatch.setenv("FOMS_NEW_AREAS", areas)
            res = client.get(f"/erp/construction/dashboard?{query}")
            assert res.status_code == 200
            seen.append(body(res.get_data(as_text=True)))
        assert seen[0] == seen[1], "옛 화면과 새 화면이 다르다"
        return seen[1]
    return read


def _plain(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


def _all(pattern: str, html: str) -> list[str]:
    return [_plain(text) for text in re.findall(pattern, html, re.S)]


def _badges(html: str) -> list[str]:
    return _all(r'<span class="(?:fld-badge|spl-b)[^>]*>.*?</span>', html)


def _rows(html: str) -> list[str]:
    return _all(r'<div class="spl-r.*?</div>', html)


def _drawing_button(html: str) -> str:
    return _all(r'<a class="fld-btn[^"]*" href="[^"]*tab=drawing[^"]*">.*?</a>', html)[0]


def _order(**more: Any) -> int:
    return split_order(**{"shipment": SHIP, **more})


def _visit(uids: list[str], photos: list[int], sign: Optional[int]) -> dict[str, Any]:
    return {"before": [], "after": photos, "signature_att_id": sign, "visit": {"date": FIRST, "item_uids": uids}}


def _after_first(**more: Any) -> int:
    """12월 28일에 1차를 마치고 사진 세 장과 서명을 받은 주문."""
    oid = _order(done=(BAR, POWDER), workflow={"stage": "PRODUCTION", "history": [STARTED, CLOSED]}, **more)
    db_session.add(OrderConstructionAttempt(
        id=str(uuid.uuid4()), order_id=oid, status="VISITED", is_current=False, evidence=_visit([BAR, POWDER], [11, 12, 13], 14)))
    db_session.commit()
    return oid


def _edit(oid: int, **values: Any) -> None:
    order = order_of(oid)
    order.structured_data = {**order.structured_data, **values}
    db_session.commit()


@pytest.mark.parametrize("who", ["crew", "office"])
def test_the_second_round_shows_only_its_own_work(look: Look, who: str) -> None:
    oid = _after_first()
    html = look(who, today=SECOND)
    assert _badges(html) == ["시공대기", "분할 2차"]
    assert _rows(html) == ["1차 12/28 홈바장 · 파우더장 시공 끝", "2차 1/6 냉장고장 이번 시공"]
    assert _drawing_button(html) == "도면 1장"
    assert 'data-action="startConstruction"' in html and f'data-split-round="2"' in html
    assert html.count("dist/split-install.css") == 1 and "완료 사진" not in html
    assert f'data-order-id="{oid}"' in html


def test_the_round_waiting_for_the_office_is_hidden_from_the_crew(look: Look) -> None:
    _after_first(hanger=True)
    assert any("완료 확인 전" in row for row in _rows(look("office", today=SECOND)))
    assert not any("완료 확인 전" in row for row in _rows(look("crew", today=SECOND)))


@pytest.mark.parametrize("who", ["crew", "office"])
def test_the_day_the_first_round_ends(look: Look, who: str) -> None:
    _after_first()
    html = look(who, today=FIRST)
    assert _badges(html) == ["1차 시공 끝", "분할 1차"]
    assert _rows(html) == ["1차 12/28 홈바장 · 파우더장 시공 끝", "2차 1/6 냉장고장 남은 시공"]
    assert "완료 사진 3장 · 서명 받았습니다" in _plain(html)
    assert "오늘 할 일은 끝났습니다. 냉장고장은 1월 6일에 시작합니다." in html
    assert 'data-action="startConstruction"' not in html and 'data-action="reuploadConstructionPhotos"' in html
    assert _drawing_button(html) == "도면 2장"


def test_a_later_look_at_the_finished_day_does_not_say_today(look: Look) -> None:
    _after_first()
    html = look("office", today="2026-12-30", day=FIRST)
    assert "오늘 할 일은" not in html and "냉장고장은 1월 6일에 시작합니다." in html
    assert "에 시작합니다." not in look("office", today=SECOND, day=FIRST)


def test_an_outsourced_item_does_not_keep_the_crew_card_open(look: Look, monkeypatch: pytest.MonkeyPatch) -> None:
    """외주 제품은 기사님이 끝낼 수 없어, 우리 제품을 모두 끝내면 기사님 카드는 끝난 것으로 보인다."""
    import foms.services.split_install.rounds as rounds_module

    monkeypatch.setattr(rounds_module, "outsource_of", lambda _order: frozenset({HANGER}))
    _after_first(hanger=True)
    crew = look("crew", today=FIRST)
    assert _badges(crew) == ["1차 시공 끝", "분할 1차"] and 'data-action="startConstruction"' not in crew
    assert _badges(look("office", today=FIRST))[0] == "시공대기"


def test_a_two_day_item_keeps_the_second_day_open(look: Look) -> None:
    """이틀 시공하는 제품이 남았으면 그날 새로 시작한 제품을 끝내도 카드는 끝나지 않는다."""
    oid = _order(days={BAR: f"{FIRST},{SECOND}", FRIDGE: SECOND}, done=(FRIDGE, POWDER))
    for html in (look("crew", today=SECOND), look("crew", today=SECOND, oid=oid)):
        assert "차 시공 끝" not in html and 'data-action="startConstruction"' in html
        assert "2차 1/6 홈바장 이번 시공" in _rows(html)


@pytest.mark.parametrize("who", ["crew", "office"])
def test_a_card_opened_early_does_not_start_the_work(look: Look, who: str) -> None:
    oid = _after_first()
    for html in (look(who, today=FIRST, day=SECOND), look(who, today=FIRST, day=SECOND, oid=oid)):
        assert 'data-action="startConstruction"' not in html and "냉장고장은 1월 6일에 시작합니다." in html
    assert 'data-action="startConstruction"' in look(who, today=SECOND, oid=oid)


def test_an_open_first_visit_does_not_leak_into_the_second_round(look: Look) -> None:
    _order(workflow={"stage": "PRODUCTION", "history": [STARTED]},
           construction={"evidence": {"before": [], "after": [1, 2, 3, 4, 5, 6], "signature_att_id": 7}})
    later = look("crew", today=FIRST, day=SECOND)
    assert _badges(later) == ["시공대기", "분할 2차"] and "완료 사진" not in later
    assert "data-action=\"openCompleteGate\"" not in later and "냉장고장은 1월 6일에 시작합니다." in later
    now = look("crew", today=FIRST)
    assert _badges(now) == ["시공중", "분할 1차"] and "6/6장" in now and 'data-action="openCompleteGate"' in now


def test_nothing_is_held_back_before_the_first_round_ends(look: Look) -> None:
    _order()
    assert 'data-action="startConstruction"' in look("crew", today="2026-12-27", day=FIRST)


def test_only_a_changed_drawing_of_this_round_is_marked(look: Look) -> None:
    oid = _after_first()
    files = order_of(oid).structured_data["drawing_current_files"]
    old = [{**row, "key": f"{row['key']}.old"} for row in files]

    def change(number: int) -> None:
        before = [*files[:number], old[number], *files[number + 1:]]
        _edit(oid, drawing_transfer_history=[{"action": "TRANSFER", "hotfix": True, "transferred_at": "2026-12-24 05:00:00",
                                              "files": files, "previous_current_files": before}])
    change(1)
    assert _drawing_button(look("office", today="2026-12-30", day=SECOND)) == "도면 1장"
    assert _drawing_button(look("office", today="2026-12-30", day=FIRST)) == "도면 바뀜 12/24"
    change(0)
    assert _drawing_button(look("office", today="2026-12-30", day=SECOND)) == "도면 바뀜 12/24"


def _thumbs(html: str) -> list[tuple[str, bool, str]]:
    """도면 작은 그림마다 (크게 볼 주소, 다른 차수인지, 딱지)."""
    found = re.findall(r'<button type="button" class="fld-detail__thumb.*?</button>', html, re.S)
    return [(re.search(r'data-fld-src="([^"]+)"', one).group(1), "data-fld-other" in one, _plain(one)) for one in found]


@pytest.mark.parametrize("who", ["crew", "office"])
def test_the_detail_folds_the_other_rounds(look: Look, who: str) -> None:
    oid = _after_first()
    html = look(who, today=SECOND, oid=oid)
    assert _badges(html)[:2] == ["시공대기", "분할 2차"] and len(_rows(html)) == 2
    assert "도면 1" in _all(r'data-fld-tab-key="drawing".*?</a>', html)[0] and "1 / 1" in html
    assert [(other, mark) for _src, other, mark in _thumbs(html)] == [(False, "이번"), (True, "시공 끝"), (True, "시공 끝")]
    assert drawing(oid, 1).split("/")[-1] in _thumbs(html)[0][0]
    assert re.search(r'data-fld-rounds hidden', html) and "1차 도면 2장 보기" in html
    assert html.index("fld-detail__thumbs") < html.index("1차 도면 2장 보기")


def test_two_drawings_of_this_round_stay_on_the_screen(look: Look) -> None:
    oid = _after_first()
    html = look("office", today=FIRST, oid=oid)
    assert [(other, mark) for _src, other, mark in _thumbs(html)] == [(False, "시공 끝"), (False, "시공 끝"), (True, "1/6")]
    assert "1 / 2" in html and "2차 도면 1장 보기" in html
    assert html.index('class="fld-detail__rounds"') > html.index("data-fld-thumb=\"1\"")


def test_a_round_without_a_drawing_says_so(look: Look) -> None:
    oid = _after_first()
    _edit(oid, drawing_current_files=order_of(oid).structured_data["drawing_current_files"][1:])
    assert _drawing_button(look("office", today=SECOND)) == "도면 없음"
    html = look("office", today=SECOND, oid=oid)
    assert "냉장고장 도면은 아직 없습니다." in html and "1차 도면 2장 보기" in html


def test_drawings_of_an_unknown_item_stay_open(look: Look) -> None:
    oid = _after_first(linked=False)
    assert _drawing_button(look("office", today=SECOND)) == "도면 3장"
    html = look("office", today=SECOND, oid=oid)
    assert "data-spl-more" not in html and "1 / 3" in html


def test_the_crew_still_cannot_see_someone_elses_drawing(look: Look) -> None:
    """같은 날 다른 기사님이 맡은 제품의 도면은 가리고, 다른 차수의 도면은 접어서 보인다."""
    oid = _after_first(shipment={"construction_workers": [CREW, "김다른"], "item_workers": {FRIDGE: [CREW], BAR: [CREW], POWDER: ["김다른"]}})
    html = look("crew", today=FIRST, oid=oid)
    assert [(other, drawing(oid, number).split("/")[-1] in src) for (src, other, _mark), number in zip(_thumbs(html), (2, 1), strict=True)] \
        == [(False, True), (True, True)]


def test_a_busy_day_shows_the_item_before_the_address(look: Look) -> None:
    for _ in range(8):
        _after_first()
    html = look("office", today=SECOND)
    assert html.count("fld-card--compact") == 8
    assert '<b class="fld-card__product">냉장고장</b> · 가짜시' in html
    assert _badges(html)[:2] == ["시공대기", "분할 2차"] and not _rows(html)


def test_finished_days_read_the_saved_photos_once(client: Any, clock: Callable[[str], None]) -> None:
    from foms.areas.construction_home.service.phone_home import build_phone_home

    clock(FIRST)
    counts = []
    for _ in range(2):
        for _ in range(2):
            _after_first()
        db_session.expunge_all()
        home, queries = count_queries(lambda: build_phone_home(db_session, user=None, mine_only=False))
        assert {card["split_photos"] for card in home["cards"]} == {3}
        counts.append(queries)
    assert counts[0] == counts[1]


def test_photos_of_two_visits_add_up_and_the_next_round_is_left_out(client: Any, clock: Callable[[str], None], monkeypatch: pytest.MonkeyPatch) -> None:
    from foms.services.construction import split_visit
    from foms.areas.construction_home.service.phone_home import build_phone_home

    clock(FIRST)
    oid = _after_first()
    visits = [(oid, _visit([BAR], [11, 12], None)), (oid, _visit([POWDER], [13, 14], 15)), (oid, _visit([FRIDGE], [90], 91))]
    monkeypatch.setattr(split_visit, "fetch_visit_evidences", lambda _db, _ids: visits)
    card = build_phone_home(db_session, user=None, mine_only=False)["cards"][0]
    assert (card["split_photos"], card["signed"]) == (4, True)


def test_inspect_photos_of_the_other_round_are_folded_in_the_detail(look: Look) -> None:
    oid = _after_first()
    for number in (1, 2, 3):
        inspect_photo(oid, number, f"photo{number}")
    for who in ("crew", "office"):
        opened, folded = look(who, today=SECOND, oid=oid).split(f'id="fld-insp-aside-{oid}" hidden>')
        assert re.findall(r'data-insp-at="(\d+)"', opened) == ["0"]
        assert re.findall(r'data-insp-at="(\d+)"', folded) == ["1", "2"]
        assert "1차 제품 사진 2장 보기" in opened
        card = look(who, today=SECOND)
        assert "공장 검수 사진 1</button>" in card and "photo1" in card and "photo2" not in card


def test_an_order_with_one_date_stays_as_it_was(look: Look) -> None:
    oid = _order(days={})
    for html in (look("office", today=FIRST), look("crew", today=FIRST, oid=oid)):
        assert "spl-" not in html and "split" not in html and "분할" not in html
    card = look("office", today=FIRST)
    assert _badges(card) == ["생산중"] and _drawing_button(card) == "도면"
    assert "1 / 3" in look("office", today=FIRST, oid=oid)


def test_an_as_visit_has_no_round(look: Look) -> None:
    from foms.services.construction import split_visit

    order: Order = order_of(_after_first())
    card = {"id": order.id, "as_visit": True, "phase": "wait"}
    row = type("Row", (), {"order": order})()
    split_visit.attach_split(db_session, [card], [row], user=None, day=SECOND, today=datetime.date(2027, 1, 6), photos_needed=2)
    assert card == {"id": order.id, "as_visit": True, "phase": "wait"}
