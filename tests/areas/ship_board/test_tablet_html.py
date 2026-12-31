"""태블릿 출고표 · 옆 창 · 협력사 희망 판: 옛 템플릿과 새 템플릿을 같은 값으로 그려 견준다.

싣는 CSS 줄은 일부러 바꿨으므로 떼어 놓고 견주고, 무엇을 싣는지는 따로 본다.
장면마다 그 장면에서만 나오는 글도 함께 본다. 둘 다 빈 화면이면 견준 것이 아니기 때문이다.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from types import SimpleNamespace

import pytest
from flask import render_template

TABLET_GRID = ("shipment/partials/tablet_ship_grid.html", "ship_board/tablet_grid.html")
SIDE_SHEET = ("shipment/partials/tablet_sheet.html", "ship_board/side_sheet.html")
BOARD = ("shipment/partials/partner_request_board.html", "ship_board/partner_board.html")
CHIP = ("shipment/partials/partner_request_chip.html", "ship_board/partner_chip.html")
DROP_BUTTON = ("shipment/partials/partner_request_drop_button.html", "ship_board/partner_drop_button.html")

LINK = re.compile(r'<link rel="stylesheet" href="[^"]*?/static/([^"?]+)[^"]*">')


def _both(app, names, **values) -> tuple[str, str]:
    """옛것과 새것을 같은 값으로 그린다."""
    with app.test_request_context("/erp/shipment"):
        return render_template(names[0], **values), render_template(names[1], **values)


def _text(html: str) -> str:
    """CSS 줄을 떼고 이어진 빈칸을 한 칸으로 줄인다."""
    return re.sub(r"\s+", " ", LINK.sub("", html)).strip()


def _same(app, names, **values) -> str:
    """옛것과 새것이 같은지 보고 새 화면 글을 돌려준다."""
    before, after = _both(app, names, **values)
    assert _text(after) == _text(before)
    return _text(after)


# ── 태블릿 출고표 ──────────────────────────────────────────────

SEPARATE = {
    "needs_item_marks": True, "badges": [("load", "상차만"), ("out", "외주")],
    "load_mark": "1공장", "unknown_names": ["이영희"],
}


def _order(number, **more):
    base = {
        "id": number, "mutation_version": 3, "orderer_name": "라홈", "customer_name": "홍길동", "product": "",
        "address": "성남 분당구 1", "manager_name": "김철수",
        "structured_data": {
            "shipment": {"construction_time": "오전 8시"},
            "items": [{"product_name": "붙박이장 300"}],
            "schedule": {"construction": {"time": "오후 2시"}},
        },
    }
    return SimpleNamespace(**{**base, **more})


def _row(number, names=("홍길동",), **more):
    """표 한 줄. order 에 준 값은 주문에, 나머지는 줄에 얹는다."""
    order = more.pop("order", {})
    base = {
        "order": _order(number, **order), "no": number, "units": 10.0, "is_as": False, "as_visit_too": False,
        "marks": False, "item_lines": None,
        "workers": [{"name": name, "color_index": i} for i, name in enumerate(names)],
    }
    return SimpleNamespace(**{**base, **more})


def _line(name, names, **more):
    base = {
        "name": name, "names": list(names), "units": 5.0, "cont": False, "last": True, "ref": f"ref-{name}",
        "load": 1, "workers": [{"name": n, "color_index": 0, "label": "외주", "kind": "out"} for n in names],
    }
    return SimpleNamespace(**{**base, **more})


def _lines(*lines, split=False, per_item=True):
    return SimpleNamespace(lines=list(lines), split=split, per_item=per_item, json=[{"name": ln.name} for ln in lines])


TWO_LINES = (_line("붙박이장", ["홍길동"], last=False), _line("신발장", [], cont=True, load=12, units=0))
LOADS = {"load_refs": ["ref-a", "ref-b"], "load_places": [1, 2]}

GRID_ROWS = {
    "시공자 하나": (_row(1), ["홍길동", "오전 8시", "10.0"]),
    "시공자 셋": (_row(1, ("홍길동", "김철수", "이영희")), ["김철수 외 1"]),
    "시공자 없음": (_row(1, ()), ["is-empty"]),
    "AS": (_row(1, is_as=True, order={"as_content_text": "레일 교체\n둘째 줄", **LOADS}), [">AS</span>", "레일 교체</span>"]),
    "AS 글 없음": (_row(1, is_as=True), ['as-head">-</span>']),
    "빈 값": (
        _row(1, units=0, order={
            "structured_data": None, "mutation_version": None, "orderer_name": None, "customer_name": None,
            "address": None, "manager_name": None,
        }),
        ['data-version=""', 'customer-name">-</span>'],
    ),
    "제품 접힘": (_row(1, item_lines=_lines(*TWO_LINES), order=LOADS), ["has-load", "ship-ld__items"]),
    "제품 펼침": (
        _row(1, item_lines=_lines(*TWO_LINES, split=True), order={**LOADS, "shipment_separate": SimpleNamespace(**SEPARATE)}),
        ["is-items", "ship-iw-line", "품목 나누기 필요", "ship-iw__marks"],
    ),
    "제품 하나 상차": (_row(1, item_lines=_lines(TWO_LINES[0]), order=LOADS), ["has-load", 'data-load-n="2"']),
    "별도 표시": (
        _row(1, ("이영희",), marks=True, order={"shipment_separate": SimpleNamespace(**SEPARATE)}),
        ["has-sep-marks", "is-unknown", "설정에 없는 이름"],
    ),
    "끝난 시공": (_row(1, order={"ship_row_main": True}), ["data-ship-main-row"]),
    "잔금 완료": (_row(1, order={"balance_paid": True}), ["잔금 완료", 'data-ship-pay="1"']),
    "알림 표시": (
        _row(1, as_visit_too=True, order={
            "partner_request_text": "희망", "partner_payment_pending": True,
            "shipment_change_alerts": [{"from_md": "11/12", "to_md": "11/13"}],
        }),
        ["AS 방문도", "협력사 희망 · 확정 대기", "입금 대기", "11/12"],
    ),
    "영업 시간만": (
        _row(1, order={"structured_data": {"schedule": {"construction": {"time": "오후 2시"}}}}),
        ['shipgrid__dim">오후 2시'],
    ),
    "그날 품목만": (
        _row(1, order={"shipment_visible_items": [{"product_name": "신발장"}, {"product_name": "거실장"}]}),
        ["신발장 외 1"],
    ),
}

#: 이름 → (고칠 수 있음, 프리랜서 화면, 이 주문을 고칠 수 있음)
WHO = {"고침": (True, False, True), "읽기만": (False, False, False), "프리랜서": (True, True, False)}


def _group(*rows, **more):
    return {"rows": list(rows), "unassigned": False, "separate": False, "as_unassigned": False, "units": 12.5, **more}


def _grid(app, who, *groups):
    can_edit, freelancer, can_edit_here = WHO[who]
    people = [{"name": "홍길동", "count": 1, "units": 10.0, "off": False, "color_index": 0}]
    return _same(
        app, TABLET_GRID,
        tablet_day_sheet={"groups": list(groups), "people": people, "total": 1, "unassigned": 0},
        can_edit_shipment=can_edit, shipment_freelancer_view=freelancer, can_edit_order_here=can_edit_here,
    )


@pytest.mark.parametrize("who", WHO)
@pytest.mark.parametrize("scene", GRID_ROWS)
def test_출고표의_줄이_옛것과_같다(app, scene, who) -> None:
    row, seen = GRID_ROWS[scene]
    html = _grid(app, who, _group(row))

    for text in seen:
        assert text in html
    # 고칠 수 있는 사람만 시공자 단추 · 상차 단추 · AS 넣기 단추를 본다.
    can_assign = who == "고침"
    assert ("data-ship-worker-cell" in html) is can_assign
    assert ("data-shipment-as-recommend-open" in html) is can_assign
    if "has-load" in html:
        assert ("data-load-all" in html) is can_assign
        assert ("data-load-chips" in html) is not can_assign


@pytest.mark.parametrize("who", WHO)
def test_출고표의_묶음이_옛것과_같다(app, who) -> None:
    elsewhere = [SimpleNamespace(count=1, name="홍길동", separate=False), SimpleNamespace(count=2, name="", separate=True)]
    html = _grid(
        app, who,
        _group(_row(1, ()), unassigned=True, elsewhere=elsewhere),
        _group(_row(2, ()), unassigned=True, as_unassigned=True),
        _group(_row(3), _row(4), _row(5, ("김철수",))),
        _group(_row(6, ()), separate=True),
    )

    assert "시공자 없음 4건 · 1건은 홍길동 묶음에 · 2건은 별도 시공 묶음에" in html
    assert "AS · 시공자 없음 1건" in html
    assert "별도 시공 1건 · 건수 제외 · 합계 12.5자" in html
    # 시공자가 같은 3번과 4번은 색이 이어지고, 다른 5번에서 끊긴다.
    ends = re.findall(r'class="foms-tablet-shipgrid__wbtn([^"]*)"', html)
    assert ends[2:5] == [" is-top", " is-bottom", " is-top is-bottom"]


@pytest.mark.parametrize("who", WHO)
def test_출고가_없는_날도_옛것과_같다(app, who) -> None:
    html = _grid(app, who)

    assert "이 날 출고가 없어요" in html and "<tr id=" not in html


def test_표_값을_받지_못해도_옛것과_같다(app) -> None:
    html = _same(app, TABLET_GRID)

    assert "이 날 출고가 없어요" in html and 'data-ship-can-assign="false"' in html


# ── 옆 창 ────────────────────────────────────────────────────

ITEMS = [
    {"product_name": "붙박이장 300", "spec_width": "3000", "quantity": 2},
    {"product_name": "", "spec": "", "quantity": 1},
]
LOAD_LINES = [
    SimpleNamespace(name="붙박이장", spec="3000", ref="ref-a", load=12, made=1),
    SimpleNamespace(name="신발장", spec="", ref="ref-b", load=2, made=2),
]
READY = SimpleNamespace(
    key="make", steps=[SimpleNamespace(state="done", label="도면"), SimpleNamespace(state="now", label="제작")],
    proc=[SimpleNamespace(state="now", label="재단", word="하는 중", count="1/2")],
    lines=[SimpleNamespace(k="자재", v="도착", mod="ok")],
)


def _sheet_values(**more):
    order = _order(7, phone="01000000000", as_received_date="2026-11-01", **more.pop("order", {}))
    base = {
        "order": order, "customer_name": "홍길동", "is_as": False, "construction_date": "2026-11-13", "load_text": "",
        "sheet_can_ack": True, "can_edit_shipment": True, "phone_digits": "01000000000", "has_as_info": False, "in_as_tab": True,
        "as_content": "", "items": ITEMS, "units": 10, "units_note": "", "our_units": "", "item_factory": None,
        "item_workers": None, "workers": ["홍길동", "김철수"], "load_lines": [], "load_edit": False, "load_size": "tab",
        "construction_time": "오전 8시", "plan_time": "", "site_memo": "문 앞 <주차>", "construction_note": "",
        "ready_view": None,
    }
    return {**base, **more}


SHEETS = {
    "보통": ({}, ["홍길동, 김철수", "11/13 출고", "문 앞 &lt;주차&gt;", "전화 걸기", "지도"]),
    "AS": ({"is_as": True, "has_as_info": True, "as_content": "레일 교체"}, ["AS 방문", "레일 교체", "?readonly=1"]),
    "AS 탭에 없는 AS": ({"is_as": True, "has_as_info": True, "in_as_tab": False}, ["AS 탭에 없는 주문이라 여기서는 기록을 볼 수 없어요"]),
    "시공 줄의 AS 내용": ({"has_as_info": True}, ["11/13 출고", "적힌 내용이 없어요"]),
    "두 공장 상차 글": ({"load_text": "상차 1공장 2장(제작 중) · 2공장 1장"}, ["data-ship-load", "foms-fac-seg"]),
    "상차 단추": ({"load_lines": LOAD_LINES, "load_edit": True}, ['data-load-mode="instant"', "data-load-both", 'data-version="3"']),
    "상차 칩": ({"load_lines": LOAD_LINES}, ["data-load-chips", "data-load-chip "]),
    "품목마다 시공자": (
        {"item_workers": [[("홍길동", "out", "외주")], []], "our_units": "5", "units_note": "(별도 5)"},
        ["품목마다 달라요", "미정", "남은 자수에서 빼는 자수: 5자", 'data-sep-kind="out"'],
    ),
    "공장 칩": ({"item_factory": [{1: 1, 2: 2}, None]}, ["2공장 2장"]),
    "준비 칸": ({"ready_view": READY}, ['data-ship-ready="make"', "하는 중"]),
    "시공일 바뀜": (
        {"order": {"shipment_change_alerts": [{"from_md": "11/12", "to_md": "11/13"}]}},
        ["foms-ship-sheet__change", "js-shipment-change-ack"],
    ),
    "메모와 영업 시간": ({"construction_note": "사다리차", "plan_time": "오후 2시"}, ["주문서 시공 메모", "영업 메모: 오후 2시"]),
    "빈 값": (
        {
            "order": {"address": "", "orderer_name": None, "mutation_version": None}, "items": [], "workers": [],
            "phone_digits": "", "construction_date": "", "construction_time": "", "site_memo": "",
            "load_lines": LOAD_LINES, "load_edit": True,
        },
        ["품목이 없어요", "아직 없음", 'data-version=""'],
    ),
}


@pytest.mark.parametrize("can_edit", [True, False], ids=["고침", "읽기만"])
@pytest.mark.parametrize("scene", SHEETS)
def test_옆_창이_옛것과_같다(app, scene, can_edit) -> None:
    more, seen = SHEETS[scene]
    html = _same(app, SIDE_SHEET, **_sheet_values(**more, can_edit_shipment=can_edit))

    for text in seen:
        assert text in html
    # 고칠 수 없는 사람에게는 적는 칸도 [저장]도 없다.
    for only_editor in ("data-tablet-assign-time", "data-tablet-assign-memo", "data-tablet-time-chip", "shipment-save"):
        assert (only_editor in html) is can_edit
    assert f'"sheet-cancel">{"취소" if can_edit else "닫기"}</button>' in html


def test_시공일_바뀜을_확인할_수_없으면_단추가_없다(app) -> None:
    alerts = {"shipment_change_alerts": [{"from_md": "11/12", "to_md": "11/13"}]}
    html = _same(app, SIDE_SHEET, **_sheet_values(order=alerts, sheet_can_ack=False))

    assert "11/12" in html and "js-shipment-change-ack" not in html


# ── 협력사 희망 판 ───────────────────────────────────────────


def _hope(number=11, **more):
    base = {
        "id": number, "customer_name": "홍길동", "date": "2026-11-13", "time": "오전", "units": 8.4, "product": "붙박이장",
        "address": "성남 분당구 판교로 아주 긴 주소가 스물네 글자를 넘을 때", "partner_name": "라홈",
        "label_partner": "라홈", "factory_tag": "",
    }
    return {**base, **more}


def _day(items, **more):
    base = {
        "date": "2026-11-13", "label": "11/13(금)", "remaining": 12.0, "is_off": False, "is_holiday": False,
        "is_tomorrow": False, "tight": False, "items": items,
    }
    return {**base, **more}


def _log(number, **more):
    base = {
        "order_id": number, "customer_name": "김철수", "at_text": "11/10 09:00", "after": "2026-11-13", "after_text": "11/13",
        "before": "", "before_text": "", "hope": "2026-11-12", "hope_text": "11/12", "time": "오전", "moved": True,
        "actor": "이영희",
    }
    return {**base, **more}


def _board_values(**more):
    base = {
        "count": 1, "history": [], "history_more": [], "days": [_day([_hope()])], "earliest": None,
        "single_partner": "", "tight_units": 10, "has_factory_tag": False,
    }
    return {**base, **more}


TOMORROW = _day([_hope()], is_tomorrow=True)
BOARDS = {
    "하루": ({}, ["남은 12", 'data-prb-chip="11"']),
    "내일": ({"earliest": TOMORROW, "days": [TOMORROW]}, ["가장 빠른 날 11/13(금) 내일 1건", "prb-soon"]),
    "내일 아님": ({"earliest": _day([_hope()])}, ["가장 빠른 날 11/13(금) 1건"]),
    "쉬는 날과 넘침": (
        {"days": [_day([], is_off=True, is_holiday=True, remaining=-3.0, tight=True)]},
        ["is-off", 'data-holiday="1"', "넘침 3", "text-danger"],
    ),
    "공장 칩": ({"has_factory_tag": True, "days": [_day([_hope(factory_tag="mixed")])]}, ["2공장 섞임"]),
    "기록 하나": ({"count": 0, "days": [], "history": [_log(21)]}, ["희망 11/12", "prb-moved", "· 이영희"]),
    "기록 여럿": (
        {
            "history": [_log(21, hope="", moved=False)],
            "history_more": [
                _log(22, before="2026-11-11", before_text="11/11"),
                _log(23, after="", before="2026-11-11", before_text="11/11", actor=""),
            ],
        },
        ["희망 날짜 없음", "바뀜", "확정 대기로 되돌림", "3건 보기", "prb-log__more"],
    ),
}


@pytest.mark.parametrize("can_set", [True, False], ids=["정함", "읽기만"])
@pytest.mark.parametrize("scene", BOARDS)
def test_협력사_희망_판이_옛것과_같다(app, scene, can_set) -> None:
    more, seen = BOARDS[scene]
    values = _board_values(**more)
    html = _same(app, BOARD, partner_request_board=values, can_set_construction_schedule=can_set)

    for text in seen:
        assert text in html
    assert f'data-can-set="{int(can_set)}"' in html
    # 시공일을 정할 수 있는 사람만 주문을 끌고 정한 날을 되돌린다.
    assert ('draggable="true"' in html) is (can_set and "data-prb-chip=" in html)
    fixed = [h for h in values["history"] + values["history_more"] if h["after"]]
    assert html.count("data-prb-revert=") == (len(fixed) if can_set else 0)


@pytest.mark.parametrize("empty", [None, _board_values(count=0, days=[])], ids=["값 없음", "빈 판"])
def test_보일_것이_없으면_판도_단추도_없다(app, empty) -> None:
    for names in (BOARD, DROP_BUTTON):
        assert _same(app, names, partner_request_board=empty, can_set_construction_schedule=True) == ""


CHIPS = {
    "보통": (_hope(), False, ["8자 · 오전", "prb-chip__co"]),
    "날짜를 앞에": (_hope(), True, ["11-13 #11"]),
    "날짜 없이 번호만": (_hope(date=""), True, [">#11 <"]),
    "2공장": (_hope(factory_tag="2"), False, [">2공장</em>"]),
    "빈 값": (_hope(units=0, time="", product="", address="", label_partner=""), False, ['제품 자수 모름">']),
}


@pytest.mark.parametrize("can_set", [True, False], ids=["정함", "읽기만"])
@pytest.mark.parametrize("scene", CHIPS)
def test_희망_주문_칩이_옛것과_같다(app, scene, can_set) -> None:
    hope, later, seen = CHIPS[scene]
    html = _same(app, CHIP, p=hope, later_chip=later, can_set_construction_schedule=can_set)

    for text in seen:
        assert text in html
    assert ('draggable="true"' in html) is can_set


@pytest.mark.parametrize("freelancer", [True, False], ids=["프리랜서", "직원"])
@pytest.mark.parametrize("earliest", [None, TOMORROW, _day([_hope()])], ids=["없음", "내일", "내일 아님"])
def test_협력사_희망_단추가_옛것과_같다(app, earliest, freelancer) -> None:
    html = _same(
        app, DROP_BUTTON, partner_request_board=_board_values(earliest=earliest), shipment_freelancer_view=freelancer,
    )

    assert ("data-prb-drop-toggle" in html) is not freelancer
    assert ("내일 1" in html) is (earliest is TOMORROW and not freelancer)


# ── 싣는 CSS ─────────────────────────────────────────────────

CHIP_CSS = "css/components/foms-factory-chip.css"
CSS_SCENES = {
    # 상차 단추 모양은 늘 싣는 출고 일정판 묶음에 들어 있어 따로 싣지 않는다.
    "출고표": (TABLET_GRID, {}, ["css/components/foms-load-pick.css"], []),
    "옆 창의 상차 단추": (
        # 옆 창은 다른 탭으로 가도 남는다. 출고 묶음의 CSS 는 그때 빠지므로 옆 창이 따로 싣는다.
        SIDE_SHEET, _sheet_values(load_lines=LOAD_LINES), ["css/components/foms-load-pick.css"], ["dist/ship-board-load-pick.css"],
    ),
    "옆 창의 두 공장 상차 글": (
        SIDE_SHEET, _sheet_values(load_text="상차 1공장 1장 · 2공장 1장"),
        [CHIP_CSS, "css/components/foms-load-split.css"], [CHIP_CSS, "dist/ship-board-load.css"],
    ),
    "옆 창의 AS 기록": (
        SIDE_SHEET, _sheet_values(has_as_info=True),
        ["css/components/foms-as-round-chart.css"], ["css/components/foms-as-round-chart.css"],
    ),
    "협력사 희망 판": (
        BOARD, {"partner_request_board": _board_values(has_factory_tag=True)},
        ["css/contexts/shipment/partner-request-board.css", CHIP_CSS], ["dist/ship-board-partner.css", CHIP_CSS],
    ),
}


@pytest.mark.parametrize("scene", CSS_SCENES)
def test_싣는_CSS_가_정한_대로_바뀐다(app, scene) -> None:
    names, values, old_css, new_css = CSS_SCENES[scene]
    before, after = _both(app, names, **values)

    assert LINK.findall(before) == old_css
    assert LINK.findall(after) == new_css


def test_옆_창이_싣는_CSS_에_상차_단추의_모양이_들어_있다() -> None:
    """이름이 비슷한 상차 글 CSS(ship-board-load.css)를 실으면 다른 탭에서 단추 모양이 풀린다."""
    folder = Path("frontend/ship_board")
    styles = json.loads((folder / "entries.json").read_text(encoding="utf-8"))["styles"]

    look = (folder / styles["ship-board-load-pick.css"]).read_text(encoding="utf-8")

    for name in (".ship-sheet-load__row", ".ship-load__btn", ".ship-load--tab"):
        assert name in look
