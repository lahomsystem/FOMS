"""휴대폰 세부 창 템플릿: 같은 값을 넣으면 옛 템플릿과 같은 창을 그린다. 상차 모양 파일만 따로 싣지 않는다."""

from __future__ import annotations

import re
from types import SimpleNamespace

import pytest
from flask import render_template

OLD, NEW = "shipment/partials/shipment_phone_sheet.html", "ship_board/phone_sheet.html"
LINK = re.compile(r'<link rel="stylesheet" href="[^"]*?/static/([^"?]+)[^"]*">')


def _load(name, places, *, outsource=False, spec="3000", ref="ref-a"):
    return {"name": name, "ref": ref, "spec": spec, "made": 1, "load": places, "outsource": outsource}


LOADS = [_load("붙박이장", 12), _load("신발장", 2, spec="", ref="ref-b"), _load("거울장", 1, outsource=True, ref="ref-c")]
ASSIGN = {"lines": [], "json": [], "multi": False, "single_ref": "", "main": False, "main_workers": []}
LINES = [{"name": "붙박이장", "names": ["홍길동"], "units": 3.25}, {"name": "신발장", "names": [], "units": 1}]
READY = SimpleNamespace(key="make", steps=[SimpleNamespace(state="now", label="제작")], proc=[],
                        lines=[SimpleNamespace(k="자재", v="도착", mod="ok")])
PHOTOS = {
    "count": 3, "viewer": [{"src": "/v/1", "by": '<b>"홍길동"</b>'}],
    "groups": [{"label": "붙박이장", "by": "홍길동", "at": "12/16 오후 2시", "photos": [{"thumb": "/t/1"}, {"thumb": "/t/2"}]},
               {"label": "", "by": "", "at": "12/15", "photos": [{"thumb": "/t/3"}]}],
}


def _values(*, phone=None, order=None, **more):
    """창이 받는 값. ``phone`` 과 ``order`` 는 그 안의 칸만 바꾼다."""
    base_phone = {
        "paid": None, "badges": [], "urgent": False, "day": {"md": "12/17", "wd": "목"}, "date": "2026-12-17",
        "orderer": "가짜 대리점", "separate": False, "load_mark": None, "unpaid": False, "partner_request": "",
        "product": "붙박이장 300W", "time": "오전 9시", "tone": "am", "as_visit_too": False, "site_extra": [],
        "manager": "이영희", "manager_tel": "01000000001", "drawing_managers": [], "drawing_tels": {},
        "workers": [], "workers_ours": [], "workers_out": [], "worker_tels": {}, "installer": False,
        "insp": {"count": 0, "viewer": [], "groups": []}, "load": {"lines": [], "places": [], "notify": []},
        "todo": None, "packing": {"split": False}, "drawing_count": 0, "rec_link": None,
        "detail_href": "/detail/7", "edit_href": "/edit/7",
    }
    base_order = {"id": 7, "address": "가짜시 가짜로 1 <2층>", "phone": "01000000000", "mutation_version": 3,
                  "structured_data": {}, "schedule_as_keeps_units": False}
    return {
        "order": SimpleNamespace(**{**base_order, **(order or {})}), "phone": {**base_phone, **(phone or {})},
        "customer_name": "홍길동", "is_as": False, "phone_digits": "01000000000", "has_as_info": False, "as_content": "",
        "units": 10, "units_note": "", "phone_assign": None, "ready_view": None, "can_edit_shipment": True,
        "sheet_can_ack": True, **more,
    }


def _load_box(places=(1, 2), notify=("홍길동",), lines=LOADS):
    return {"load": {"lines": lines, "places": list(places), "notify": list(notify)}}


#: 장면마다 (넣는 값, 창에 꼭 있어야 할 글, 있으면 안 되는 글)
SCENES = {
    "보통": ({}, ["12/17 목 출고 · 가짜 대리점 · 7", "가짜로 1 &lt;2층&gt;", 'class="is-miss">미정'], ["data-ship-load", "AS 방문"]),
    "AS": (
        {"is_as": True, "has_as_info": True, "as_content": "<레일> 교체"},
        ['class="ship-ph-as">AS 방문<', "&lt;레일&gt; 교체"], ["<dt>제품", "목 출고"],
    ),
    "AS 내용이 비었을 때": ({"has_as_info": True}, ["적힌 내용이 없어요", "<dt>제품"], []),
    "머리의 배지": (
        {"phone": {"paid": True, "badges": [("self", "직접 시공")], "urgent": True, "separate": True, "load_mark": "1공장"}},
        ["잔금 완료", 'data-sep-kind="self"', "긴급", "건수 제외 · 1공장"], [],
    ),
    "알림 세 줄": (
        {"order": {"shipment_change_alerts": [{"from_md": "12/16", "to_md": "12/17"}]},
         "phone": {"unpaid": True, "partner_request": "12/20 오전"}},
        ["js-shipment-change-ack", "data-shipment-partner-unpaid", "협력사 희망 12/20 오전 · 확정 대기"], [],
    ),
    "바뀐 날을 확인할 수 없는 사람": (
        {"order": {"shipment_change_alerts": [{"from_md": "12/16", "to_md": "12/17"}]}, "sheet_can_ack": False},
        ["12/16"], ["js-shipment-change-ack"],
    ),
    "빈 칸": (
        {"order": {"address": "", "mutation_version": None}, "phone_digits": "",
         "phone": {"day": None, "date": "", "orderer": "", "product": "", "time": "", "tone": "", "manager": "",
                   "manager_tel": "", "edit_href": ""}},
        ["시간 미정", "<dt>주소</dt><dd>-</dd>", "영업<b>-</b>", "도면<b>-</b>"], ["전화 걸기", "지도", "주문 수정", "data-date"],
    ),
    "담당 전화": (
        {"phone": {"drawing_managers": ["김철수", "이영희"], "drawing_tels": {"김철수": "01000000002"},
                   "workers": ["홍길동", "김철수", "이영희"], "workers_ours": ["홍길동", "김철수"], "workers_out": ["이영희"],
                   "worker_tels": {"홍길동": "01000000003"}}},
        ['<a href="tel:01000000002">김철수</a>, 이영희', '<a href="tel:01000000003">홍길동</a>, 김철수 · 외주 이영희'], ["미정"],
    ),
    "영업 전화 없음": ({"phone": {"manager_tel": "", "workers_out": ["이영희"]}}, ["영업<b>이영희</b>", "<b>외주 이영희</b>"], []),
    "딸린 칸": (
        {"units_note": "(별도 5)", "phone": {"as_visit_too": True, "site_extra": ["사다리차", "<폐기물>"], "tone": ""}},
        ["AS 방문도", "사다리차, &lt;폐기물&gt;", "(별도 5)"], ["data-tone"],
    ),
    "시공자 하나로 고르기": (
        {"phone_assign": {**ASSIGN, "single_ref": "ref-a"}, "phone": {"paid": False, "workers": ["홍길동"]}},
        ["시공자 바꾸기", 'data-item-ref="ref-a"', 'data-units="10"', 'data-ship-pay="0"', 'data-is-as="0"'], ["data-ship-main-row"],
    ),
    "AS 줄의 시공자": (
        {"phone_assign": ASSIGN, "is_as": True, "order": {"mutation_version": None}},
        ["시공자 고르기</button>", 'data-units="0"', 'data-is-as="1"', 'data-version=""'], ["data-item-ref"],
    ),
    "자수를 세는 AS 줄": ({"phone_assign": ASSIGN, "is_as": True, "order": {"schedule_as_keeps_units": True}}, ['data-units="10"'], []),
    "본 시공자 줄": (
        {"phone_assign": {**ASSIGN, "main": True, "main_workers": ["김철수"]}, "phone": {"workers": ["홍길동"], **_load_box()}},
        ["data-ship-main-row", "data-workers='[\"\\uae40\\ucca0\\uc218\"]'"], ["data-load-mode", "data-load-save"],
    ),
    "제품마다 시공자": (
        {"phone_assign": {**ASSIGN, "multi": True, "lines": LINES, "json": [{"ref": "ref-a", "name": "'가'"}]}},
        ["홍길동 · 품목 2개", 'data-units="3.2"', 'data-item-index="1"', "신발장 시공자 고르기"], ["data-item-ref"],
    ),
    "준비 칸": ({"ready_view": READY}, ['data-ship-ready="make"'], []),
    "검수 사진": (
        {"phone": {"insp": PHOTOS}}, ["공장 검수 사진 3장", "붙박이장 · 검수 홍길동 · 12/16 오후 2시", 'data-insp-at="2"', "검수 사진 3 크게"],
        ["아직 올라온 사진이", '<b>"홍길동"'],
    ),
    "상차 고치기": (
        {"phone_assign": ASSIGN, "phone": _load_box()},
        ['data-load-mode="staged"', "두 곳 들러요", "외주에서 따로 시공해요", "data-load-save", "저장하면 홍길동 님께", "3000 · 1공장에서"], [],
    ),
    "상차를 알릴 사람 없음": ({"phone_assign": ASSIGN, "phone": _load_box((2,), ())}, ["2공장 한 곳", "data-load-msg"], ["data-load-note"]),
    "상차 읽기": ({"phone": _load_box((1,))}, ["1공장 한 곳", 'data-sep-kind="outsource">외주'], ["data-load-mode", "data-load-save"]),
    "외주만": ({"phone_assign": ASSIGN, "phone": _load_box((), (), LOADS[2:])}, ["외주만 있어요"], ["data-load-save"]),
    "할 일": (
        {"phone": {"todo": {"reason": "도면을 기다려요", "href": "/todo?a=1&b=2", "label": "도면 창구"}}},
        ["도면을 기다려요", 'href="/todo?a=1&amp;b=2">도면 창구'], [],
    ),
    "할 일 까닭만": ({"phone": {"todo": {"reason": "기다려요", "href": "", "label": ""}}}, ["ship-ph-todo__why"], ["ship-ph-btn--pri"]),
    "단추 모두": (
        {"phone": {"packing": {"split": True}, "drawing_count": 4,
                   "rec_link": {"shipment_order_id": 7, "as_order_id": 24, "as_info_id": None}},
         "order": {"structured_data": {"shipment": {"item_workers": {"ref-a": ["홍길동"]}}}}},
        ["data-foms-pf-trigger", "도면 4장", "part=drawings", 'data-as-info-id=""', 'data-item-split="1"', "QR 라벨"],
        ["data-foms-packing-trigger"],
    ),
    "시공팀": (
        {"phone": {"installer": True}}, ["패킹 열기", "data-foms-packing-trigger"],
        ["QR 라벨", "주문 열기", "주문 수정", "출고 정보 수정"],
    ),
}


def _both(app, **values) -> tuple[str, str]:
    with app.test_request_context("/erp/shipment"):
        return render_template(OLD, **values), render_template(NEW, **values)


def _lines(html: str) -> list[str]:
    return [line.strip() for line in LINK.sub("", html).splitlines() if line.strip()]


@pytest.mark.parametrize("can_edit", [True, False], ids=["고침", "읽기만"])
@pytest.mark.parametrize("scene", SCENES)
def test_세부_창이_옛것과_같다(app, scene, can_edit) -> None:
    more, seen, unseen = SCENES[scene]
    before, after = _both(app, **_values(**{"can_edit_shipment": can_edit, **more}))

    assert _lines(after) == _lines(before)
    if can_edit:
        assert [text for text in seen if text not in after] == []
        assert [text for text in unseen if text in after] == []
    else:
        for only_editor in ("data-shipment-mobile-edit-trigger", "js-shipment-as-rec-cancel", "data-load-save"):
            assert only_editor not in after


def test_권한_값이_없으면_옛것처럼_고치지_못한다(app) -> None:
    values = _values(order={"shipment_change_alerts": [{"from_md": "12/16", "to_md": "12/17"}]})
    del values["can_edit_shipment"], values["sheet_can_ack"]
    before, after = _both(app, **values)

    assert _lines(after) == _lines(before)
    assert "출고 정보 수정" not in after and "js-shipment-change-ack" not in after


def test_상차_모양_파일을_창에서_다시_싣지_않는다(app) -> None:
    before, after = _both(app, **_values(phone=_load_box()))

    assert LINK.findall(before) == ["css/components/foms-load-pick.css"]
    assert LINK.findall(after) == []
