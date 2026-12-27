"""휴대폰 출고 화면 템플릿: 같은 값을 넣으면 옛 템플릿과 같은 화면을 그린다. 싣는 파일만 정해 둔 대로 다르다."""

from __future__ import annotations

import copy
import re
from pathlib import Path
from typing import Any

import pytest
from jinja2 import Environment, FileSystemLoader

ROOT = Path(__file__).resolve().parents[3]
PAGES = Environment(loader=FileSystemLoader(ROOT / "templates"), autoescape=True)
OLD = "shipment/partials/"
NEW = "ship_board/"
PAIRS = {
    "phone": (OLD + "shipment_phone.html", NEW + "phone.html"),
    "drawings": (OLD + "shipment_phone_drawings.html", NEW + "phone_drawings.html"),
    "edit": (OLD + "shipment_mobile_edit_sheet.html", NEW + "phone_edit.html"),
}
DAY = "2026-12-17"
LOADS = re.compile(r"<link\b[^>]*>|<script\b[^>]*>.*?</script>", re.S)
FILES = re.compile(r'(?:href|src)="/static/([^"]+)"')
PICK = "css/components/foms-load-pick.css"
CHIP = "css/components/foms-factory-chip.css"


def _url(name: str, **values: Any) -> str:
    """주소에 넣은 값이 그대로 보이는 가짜 url_for. 빈 값은 진짜처럼 뺀다."""
    return f"/{name}?" + "&".join(f"{key}={value}" for key, value in values.items() if value is not None)


# 다른 구역의 갈림 줄은 옛 쪽으로 그린다.
PAGES.globals.update(url_for=_url, asset_url=lambda path: f"/static/{path}", area_is_new=lambda area: False)


def draw(name: str, values: dict[str, Any]) -> str:
    return PAGES.get_template(name).render(**copy.deepcopy(values))


def lines(html: str) -> list[str]:
    """싣는 줄을 빼고 글자가 있는 줄만."""
    return [line.strip() for line in LOADS.sub("", html).splitlines() if line.strip()]


def same(kind: str, values: dict[str, Any]) -> str:
    """두 템플릿이 같은 화면을 그리는지 보고 새 화면을 준다."""
    old_name, new_name = PAIRS[kind]
    new = draw(new_name, values)
    assert lines(new) == lines(draw(old_name, values))
    return new


def row(**changes: Any) -> dict[str, Any]:
    return {"id": 71, "customer": "홍길동", "paid": None, "time": "오전 9시", "tone": "am", "product": "붙박이장 외 1",
            "load": [], "address": "가짜시 가짜로 1", "workers": ["김철수"], "outsource": [], "is_as": False,
            "as_visit_too": False, "ready": {"key": "make", "label": "제작 중"}, "badges": [], "separate": False,
            "units": 3.0, "photos": 0, "day": DAY, **changes}


ROWS = {
    "보통": row(),
    "시간 없음": row(time="", tone=""),
    "시간 색 없음": row(time="협의", tone=""),
    "AS 방문": row(is_as=True, ready=None),
    "준비 없음": row(ready=None),
    "도면 늦음": row(ready={"key": "late", "label": "도면 늦음"}),
    "상차 1": row(load=[1]),
    "상차 두 곳": row(load=[1, 2]),
    "잔금 완료": row(paid=True),
    "잔금 아직": row(paid=False),
    "사진": row(photos=4),
    "별도": row(separate=True, badges=[("outsource", "외주 시공"), ("self", "직접 시공")]),
    "외주만": row(workers=[], outsource=["이영희"]),
    "우리와 외주": row(workers=["김철수", "홍길동"], outsource=["이영희"]),
    "시공자 없음": row(workers=[]),
    "주소 없음": row(address=""),
    "특수 글자": row(customer='<b>"홍길동"</b>', address="가&나'다", product="<i>장</i>", workers=["<김철수>"]),
}
LABELS = {
    "오늘": {"rel": "오늘", "md": "12/17", "wd": "목", "off": False},
    "쉬는 날": {"rel": "", "md": "12/19", "wd": "토", "off": True},
}


def group(kind: str, rows: list, **changes: Any) -> dict[str, Any]:
    return {"kind": kind, "name": "김철수", "color": 3, "count": len(rows), "units": 3.0, "rows": rows, **changes}


def day_part(*groups: dict[str, Any], **changes: Any) -> dict[str, Any]:
    return {"groups": list(groups), "summary": [], "total": 0, "only_extra": False, **changes}


def page(mode: str = "day", *, phone: dict[str, Any] | None = None, **changes: Any) -> dict[str, Any]:
    """화면이 받는 값. phone 은 ship_phone 안을, 나머지는 바깥 값을 바꾼다."""
    ship_phone = {
        "mode": mode, "day": day_part(), "days": [], "capped": False, "tabs": False,
        "view": "mine" if mode == "mine" else "all", "keep": {}, "mine": None, "label": LABELS["오늘"], "range": None,
        "packing_split": False, "item_factory": False,
        "people": [{"name": "김철수 '가'", "count": 0, "color_index": 1}],
        **({"mine": {"count": 0, "late": 0, "load_plan": [], "load_notices": []}} if mode == "mine" else {}),
        **(phone or {}),
    }
    return {"ship_phone": ship_phone, "selected_date": DAY, "today_date": DAY, "search_q": "",
            "construction_panel_dates": [], "can_edit_shipment": False, "shipment_freelancer_view": False, **changes}


@pytest.mark.parametrize("name", ROWS)
def test_하루_출고표의_줄이_옛것과_같다(name) -> None:
    html = same("phone", page(phone={"day": day_part(group("worker", [ROWS[name]]))}))
    assert html.count('data-ship-ph-row="71"') == 1


@pytest.mark.parametrize("name", ROWS)
@pytest.mark.parametrize("mode", ["mine", "search"])
def test_내_주문과_찾은_결과의_줄이_옛것과_같다(mode, name) -> None:
    html = same("phone", page(mode, phone={"days": [{"day": DAY, "label": LABELS["오늘"], "rows": [ROWS[name]]}]}))
    assert html.count("ship-ph-row--find") == 1


@pytest.mark.parametrize("label", LABELS)
def test_날짜_머리가_옛것과_같다(label) -> None:
    days = [{"day": DAY, "label": LABELS[label], "rows": [row(), row(id=72)]},
            {"day": "2026-12-20", "label": LABELS["쉬는 날"], "rows": [row(id=73)]}]
    assert same("phone", page("search", phone={"days": days})).count("ship-ph-day__h") == 2
    same("phone", page(phone={"label": LABELS[label]}))


@pytest.mark.parametrize("groups", [
    [],
    [group("worker", [row()]), group("worker", [row(id=72)], name="<이영희>", units=0)],
    [group("sep", [row()]), group("as_miss", [row(is_as=True)]), group("none", [row()])],
    [group("worker", [row(load=[1]), row(id=72, load=[1, 2]), row(id=73, load=[2])])],
    [group("worker", [row(load=[1])])],
    [group("worker", [row(load=[2])])],
], ids=["빈 날", "시공자 둘", "별도와 미정", "상차 두 곳", "상차 1", "상차 2"])
@pytest.mark.parametrize("extra", [
    {}, {"only_extra": True},
    {"summary": [{"key": "late", "label": "도면 늦음", "n": 1}, {"key": "make", "label": "제작 중", "n": 2}]},
], ids=["요약 없음", "AS와 별도뿐", "요약"])
def test_하루_요약과_묶음이_옛것과_같다(groups, extra) -> None:
    same("phone", page(phone={"day": day_part(*groups, **extra)}))


def test_상차_건수는_곳마다_센다() -> None:
    rows = [row(load=[1]), row(id=72, load=[1, 2]), row(id=73, load=[2]), row(id=74, load=[1])]
    html = same("phone", page(phone={"day": day_part(group("worker", rows))}))
    total = html.split("data-ship-day-load>")[1].split("</p>")[0]
    assert re.findall(r"<b>(.*?)</b>", total) == ["3건", "2건", "1"]


CHIPS = [
    {"date": "2026-12-16", "weekday": 2, "count": 0, "as_count": 0, "separate_count": 0},
    {"date": DAY, "weekday": 3, "count": 4, "as_count": 1, "separate_count": 0},
    {"date": "2026-12-19", "weekday": 5, "count": 2, "as_count": 0, "separate_count": 3, "is_weekend": True},
    {"date": "2026-12-25", "weekday": 4, "count": 1, "as_count": 2, "separate_count": 3, "is_holiday": True},
]


@pytest.mark.parametrize("today", [DAY, "2026-12-16"], ids=["오늘", "다른 날"])
@pytest.mark.parametrize("ranged", [None, ("2026-12-17", "2026-12-31")], ids=["하루", "기간"])
@pytest.mark.parametrize("keep", [{}, {"ship_view": "all", "manager": "홍길동 & 김철수"}], ids=["값 없음", "잇는 값"])
def test_날짜_칩이_옛것과_같다(today, ranged, keep) -> None:
    html = same("phone", page(phone={"range": ranged, "keep": keep}, today_date=today, construction_panel_dates=CHIPS))
    assert html.count("is-sel") == (0 if ranged else 1)
    assert same("phone", page(selected_date="", construction_panel_dates=CHIPS)).count(f'value="{DAY}"') == 1


@pytest.mark.parametrize("mode", ["day", "mine", "search"])
@pytest.mark.parametrize("tabs", [True, False], ids=["탭", "탭 없음"])
@pytest.mark.parametrize("view", ["mine", "all"])
@pytest.mark.parametrize("query", ["", '홍길동 "<1>"'], ids=["말 없음", "찾는 말"])
def test_머리와_탭이_옛것과_같다(mode, tabs, view, query) -> None:
    mine = {"count": 5, "late": 2, "load_plan": [], "load_notices": []} if mode == "mine" else None
    html = same("phone", page(mode, phone={"tabs": tabs, "view": view, "mine": mine, "keep": {"ship_view": view}},
                              search_q=query))
    assert html.count("ship-ph-tab__late") == int(tabs and mode == "mine")
    assert html.count("js-shipment-export-trigger") == int(mode != "search")


@pytest.mark.parametrize("mode", ["day", "mine", "search"])
@pytest.mark.parametrize(("edit", "freelancer"), [(True, False), (True, True), (False, False)])
def test_권한에_따라_보이는_것이_옛것과_같다(mode, edit, freelancer) -> None:
    html = same("phone", page(mode, can_edit_shipment=edit, shipment_freelancer_view=freelancer))
    allowed = edit and not freelancer
    assert f'data-ship-can-assign="{str(allowed).lower()}"' in html
    assert html.count("data-shipment-as-recommend-open") == int(allowed and mode == "day")
    assert html.count('id="erp-shipment-mobile-edit-sheet"') == int(edit)


def test_권한_값이_없을_때도_옛것과_같다() -> None:
    values = page()
    del values["can_edit_shipment"], values["shipment_freelancer_view"]
    assert 'data-ship-can-assign="false"' in same("phone", values)


@pytest.mark.parametrize("changes", [{"_dayoff_admin": True}, {"wide_viewport_surfaces": True}])
def test_휴무_줄과_넓은_화면_표시가_옛것과_같다(changes) -> None:
    html = same("phone", page(**changes))
    assert html.count("data-fdo-admin-bar") == int("_dayoff_admin" in changes)
    assert html.count("x-ignore") == int("wide_viewport_surfaces" not in changes)


STOP_1 = {"place": 1, "stops": [{"name": "김철수", "count": 2}, {"name": "<이영희>", "count": 1}]}
STOP_2 = {"place": 2, "stops": [{"name": "홍길동", "count": 3}]}


@pytest.mark.parametrize("plan", [[], [STOP_1], [STOP_2, STOP_1]], ids=["없음", "한 곳", "두 곳"])
def test_상차_순서가_옛것과_같다(plan) -> None:
    mine = {"count": 1, "late": 0, "load_plan": plan, "load_notices": ["홍길동 상차지가 <바뀌었어요>", "둘째"]}
    html = same("phone", page("mine", phone={"mine": mine}))
    assert html.count("data-load-plan-place") == len(plan)
    assert html.count("data-ship-load-notice") == (2 if plan else 0)


@pytest.mark.parametrize("capped", [True, False])
def test_찾은_결과가_없거나_많을_때도_옛것과_같다(capped) -> None:
    html = same("phone", page("search", phone={"capped": capped}))
    assert html.count("ship-ph-note") == int(capped)
    assert "찾는 주문이 없어요" in html


@pytest.mark.parametrize("drawings", [
    None, [],
    [{"thumb": "/t/1", "view": "/v/1", "download": "/d/1", "label": '<1층> "가"'}, {"thumb": "/t/2", "view": "/v/2"}],
], ids=["값 없음", "0장", "두 장"])
def test_도면_미리보기가_옛것과_같다(drawings) -> None:
    html = same("drawings", {"drawings": drawings})
    assert html.count("<img") == len(drawings or [])


def test_고치기_창은_옛것과_같고_스크립트를_싣지_않는다() -> None:
    assert "<script" not in same("edit", {})
    assert "<script" not in draw(PAIRS["phone"][1], page(can_edit_shipment=True)).split("erp-shipment-mobile-edit-sheet")[1]


def _files(which: int, values: dict[str, Any]) -> list[str]:
    return FILES.findall(draw(PAIRS["phone"][which], values))


def test_싣는_파일은_정해_둔_것만_바뀐다() -> None:
    plan = {"count": 1, "late": 0, "load_plan": [STOP_1], "load_notices": []}
    full = {"day": day_part(group("worker", [row()]))}
    assert _files(0, page(phone=full)) == [PICK]
    assert _files(0, page("mine", phone={"mine": plan})) == [PICK]
    assert _files(1, page(phone=full)) == _files(1, page("mine", phone={"mine": plan})) == []
    split = page("search", phone={"item_factory": True})
    assert _files(0, split) == [CHIP, "css/components/foms-load-split.css"]
    assert _files(1, split) == [CHIP, "dist/ship-board-load.css"]
    packing = page("search", phone={"packing_split": True})
    assert _files(1, packing) == _files(0, packing) != []
