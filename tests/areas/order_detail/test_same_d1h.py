"""주문 상세 화면: 옛 템플릿과 새 템플릿에 같은 값을 넣으면 같은 화면이 나온다.

달라도 되는 것은 아래 셋뿐이다.
1. 타임라인 단계 색: ``style=`` 이 class(``…--sc-<단계>``)로 바뀌었다. 여러 화면이 여는 창의 것은 옛것 그대로다.
2. 화면 전체와 라벨 장에서 부르는 CSS · 스크립트 파일이 새 묶음(``dist/…``)으로 바뀌었다.
3. 라벨 장의 ``<script>`` 안 코드가 파일로 나갔다.
"""

from __future__ import annotations

import re
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

import pytest
from flask import render_template

from foms.services.order_timeline_v3 import STAGE_SEQUENCE

ROOT = Path(__file__).resolve().parents[3]
STAGE_STYLE = {"--foms-sc:var(--foms-st-": "foms-tl-item--sc-"}


class _Tokens(HTMLParser):
    """태그 · 속성 순서 · 글자를 차례대로 모은다. 빈칸은 하나로 줄이고 주석은 뺀다."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tokens: list[tuple[Any, ...]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        cleaned: list[tuple[str, str | None]] = []
        color = ""
        for name, value in attrs:
            if value is not None:
                value = " ".join(value.split())
                value = re.sub(r"(/static/[^?]+)\?.*$", r"\1", value)
            if name == "style" and value:
                prefix = next((p for p in STAGE_STYLE if value.startswith(p)), None)
                if prefix:
                    color = STAGE_STYLE[prefix] + value[len(prefix):].rstrip(")")
                    continue
            cleaned.append((name, value))
        if ("name", "csrf-token") in cleaned:
            cleaned = [(n, "" if n == "content" else v) for n, v in cleaned]  # 요청마다 새로 만드는 값이다
        if color:
            cleaned = [(n, f"{v} {color}" if n == "class" else v) for n, v in cleaned]
        self.tokens.append(("start", tag, tuple(cleaned)))

    def handle_endtag(self, tag: str) -> None:
        self.tokens.append(("end", tag))

    def handle_data(self, data: str) -> None:
        text = " ".join(data.split())
        if text:
            self.tokens.append(("text", text))


def _tokens(html: str) -> list[tuple[Any, ...]]:
    parser = _Tokens()
    parser.feed(html)
    parser.close()
    return parser.tokens


def _take_files(tokens: list[tuple[Any, ...]]) -> tuple[list[tuple[Any, ...]], list[str]]:
    """CSS · 스크립트 태그를 따로 뽑아 (나머지, 파일 이름 차례)로 돌려준다. 태그 안 코드도 이름 ``inline`` 으로 남긴다."""
    rest: list[tuple[Any, ...]] = []
    files: list[str] = []
    inside = False
    for token in tokens:
        if token[0] == "start" and token[1] in ("link", "script"):
            attrs = dict(token[2])
            url = attrs.get("href") if token[1] == "link" else attrs.get("src")
            inside = token[1] == "script"
            files.append(url.split("/static/", 1)[-1] if url else "inline")
        elif inside:
            inside = token != ("end", "script")
        else:
            rest.append(token)
    return rest, files


def _quest(**changed: Any) -> dict[str, Any]:
    quest = {
        "title": "실측 하기", "approve_label": "실측 완료", "approve_confirm": "넘길까요?", "approval_mode": "assignee",
        "can_assignee_approve": True, "assignee_approval": {}, "approvable_teams": [], "approve_blocked": False,
        "approve_blocked_reason": "고객컨펌이 먼저입니다", "is_done": False, "can_retransition": False,
        "retransition_label": "다음 단계로", "retransition_confirm": "다시 넘길까요?", "done_label": "실측 완료됨",
        "required_approvals": [], "team_approvals": {},
    }
    return {**quest, **changed}


def _category(key: str, **changed: Any) -> dict[str, Any]:
    files = [
        {"view_url": "/f/1", "thumb_url": "/t/1", "tile_url": "/s/1", "category": key, "label": "거실", "download_url": "/d/1"},
        {"category": key, "label": "미리보기 없음"},
    ]
    return {"key": key, "label": key.upper(), "count": 2, "items": files, **changed}


def _rounds() -> list[dict[str, Any]]:
    name = {"name": "도면", "filename": "as.pdf", "view_url": "/v", "download_url": "/d", "thumbnail_url": "/t"}
    return [{"no": 1, "sent_label": "1월 2일", "files": [
        {**name, "is_image": True, "is_pdf": False}, {**name, "is_image": False, "is_pdf": True},
        {**name, "is_image": False, "is_pdf": False}]}]


def _timeline(current: int) -> dict[str, Any]:
    stages = [
        {"code": code, "label": label, "sc": sc, "when": "1/2" if i < current else "", "who": "홍길동" if i == 1 else "",
         "note": "메모" if i == 0 else "", "state": "done" if i < current else "current" if i == current else "pending"}
        for i, (code, label, sc) in enumerate(STAGE_SEQUENCE)
    ]
    return {"order_id": 7, "customer_name": "김철수", "current_code": stages[current]["code"],
            "current_label": stages[current]["label"], "stages": stages}


def _order(**changed: Any) -> dict[str, Any]:
    item = {"index": 1, "title": "붙박이장", "summary": "흰색", "collapsed_default": False, "cancel_label": "",
            "spec_rows": [], "attachment_categories": [_category("measure"), _category("as", as_rounds=_rounds())]}
    order = {
        "id": 7, "customer_name": "김철수", "phone": "010-0000-0000", "address": "시험시 시험구 1", "stage": "MEASURE",
        "stage_code": "MEASURE", "stage_badge_label": "실측", "alerts": {"urgent": True}, "product_subtitle": "붙박이장",
        "current_quest": _quest(), "product_items": [item, {**item, "index": 2, "collapsed_default": True,
                                                            "cancel_label": "취소", "attachment_categories": []}],
        "common_attachment_categories": [_category("etc"), _category("drawing")], "timeline_events": [{"title": "접수", "meta": "1/2", "done": True}],
        "amount_summary": {}, "role_assignees": {},
    }
    return {**order, **changed}


def _page(**changed: Any) -> dict[str, Any]:
    values = {"order": _order(), "timeline": _timeline(1), "can_edit_erp": True, "show_amounts": True,
              "mobile_delete": None, "as_schedule_drift": None, "mobile_shell_title": "주문 상세"}
    return {**values, **changed}


TEAM = {"approval_mode": "team", "required_approvals": ["CS", "MEASURE", "DRAWING"], "approvable_teams": ["MEASURE"],
        "team_approvals": {"CS": {"approved": True}, "DRAWING": False}, "approve_blocked": True}
CASES = {
    "기본": _page(),
    "승인_막힘": _page(order=_order(stage="DRAWING", stage_code="DRAWING", current_quest=_quest(approve_blocked=True))),
    "팀_승인": _page(order=_order(current_quest=_quest(**TEAM))),
    "이미_승인": _page(order=_order(current_quest=_quest(assignee_approval={"approved": True}))),
    "다시_넘기기": _page(order=_order(current_quest=_quest(is_done=True, can_retransition=True))),
    "끝난_작업": _page(order=_order(current_quest=_quest(is_done=True))),
    "보드_상태": _page(order=_order(board_state={"title": "보류", "link_endpoint": "", "label": ""})),
    "빈_주문": _page(order=_order(phone="", address="", current_quest=None, product_items=[], alerts={},
                                common_attachment_categories=[], timeline_events=[], attachments_count=3),
                   timeline={"stages": []}, show_amounts=False, can_edit_erp=False),
}


@pytest.fixture(autouse=True)
def _old_switches(monkeypatch):
    monkeypatch.delenv("FOMS_NEW_AREAS", raising=False)


def _render(app, name: str, values: dict[str, Any]) -> str:
    with app.test_request_context("/erp/orders/7/mobile"):
        return render_template(name, **values)


@pytest.mark.parametrize("values", CASES.values(), ids=CASES.keys())
def test_detail_body_draws_the_same(app, values):
    old = _tokens(_render(app, "orders/partials/order_detail_mobile_v2.html", values))
    new = _tokens(_render(app, "order_detail/order_detail_mobile_v2.html", values))
    assert len(old) > 100
    old_body, old_files = _take_files(old)
    new_body, new_files = _take_files(new)
    assert new_body == old_body
    assert new_files == old_files


@pytest.mark.parametrize("current", range(len(STAGE_SEQUENCE)))
def test_timelines_draw_the_same(app, current):
    values = {"timeline": _timeline(current)}
    for name in ("order_detail_timeline_stages.html", "order_timeline_sheet_body.html"):
        old = _render(app, "orders/partials/" + name, values)
        new = _render(app, "order_detail/" + name, values)
        assert ("style=" in new) == (name == "order_timeline_sheet_body.html")
        assert _tokens(new) == _tokens(old)


def test_whole_page_changes_only_the_files_it_loads(app):
    old_body, old_files = _take_files(_tokens(_render(app, "orders/mobile_order_detail.html", CASES["기본"])))
    new_body, new_files = _take_files(_tokens(_render(app, "order_detail/mobile_order_detail.html", CASES["기본"])))
    assert new_body == old_body
    swapped = {"css/components/foms-order-timeline.css": "dist/order-detail.css",
               "js/foms/mobile-detail-attachments.js": "dist/order-detail.js"}
    gone = {"js/foms/mobile-detail-products.js", "js/foms/mobile-detail-quest.js"}
    assert new_files == [swapped.get(f, f) for f in old_files if f not in gone]


def test_delete_parts_follow_the_order_trash_switch(app, monkeypatch):
    values = _page(mobile_delete={"can_delete": True})
    old_files = _take_files(_tokens(_render(app, "order_detail/mobile_order_detail.html", values)))[1]
    assert "js/foms/mobile-detail-delete.js" in old_files and "dist/order-trash.js" not in old_files
    monkeypatch.setenv("FOMS_NEW_AREAS", "order_trash")
    new_files = _take_files(_tokens(_render(app, "order_detail/mobile_order_detail.html", values)))[1]
    assert "dist/order-trash.js" in new_files and "dist/order-trash.css" in new_files
    assert "js/foms/mobile-detail-delete.js" not in new_files and "css/components/foms-mobile-delete.css" not in new_files


def test_label_sheet_changes_only_the_files_it_loads(app):
    values = {"order": {"id": 7}, "customer_name": "김철수", "product_line": "붙박이장"}
    old_body, old_files = _take_files(_tokens(_render(app, "orders/label.html", values)))
    new_body, new_files = _take_files(_tokens(_render(app, "order_detail/label.html", values)))
    assert new_body == old_body
    assert "inline" in old_files
    swapped = {"css/components/foms-order-label.css": "dist/order-detail-label.css", "inline": "dist/order-detail-label.js"}
    assert new_files == [swapped.get(f, f) for f in old_files]


def test_every_stage_has_a_color_rule():
    css = (ROOT / "frontend/order_detail/mobile/foms-order-timeline.css").read_text(encoding="utf-8")
    for _code, _label, sc in STAGE_SEQUENCE:
        assert f".foms-tl-item--sc-{sc} {{ --foms-sc: var(--foms-st-{sc}); }}" in css, sc
        assert f"--foms-st-{sc}:" in css and f"--st-{sc}:" in css, sc


def test_removed_hero_rules_stay_in_extras():
    def rules(path: str) -> list[str]:
        css = re.sub(r"/\*.*?\*/", "", (ROOT / path).read_text(encoding="utf-8"), flags=re.S)
        css = re.sub(r"@media[^{]*\{", "", css)  # 규칙 글만 견준다(세 규칙은 두 파일에서 같은 폭 조건 안에 있다)
        return [" ".join(rule.split()).replace("'", '"') for rule in re.findall(r"[^{}]+\{[^{}]*\}", css)]

    old = rules("static/css/components/foms-detail-hero.css")
    new = rules("frontend/order_detail/mobile/foms-detail-hero.css")
    extras = rules("frontend/order_detail/mobile/foms-detail-extras.css")
    removed = [rule for rule in old if rule not in new]
    assert len(removed) == 3 and all(rule in extras for rule in removed)
    bundle = (ROOT / "templates/partials/shared/css_bundles/foms-mobile-surfaces.html").read_text(encoding="utf-8")
    assert bundle.index("foms-detail-hero.css") < bundle.index("foms-detail-extras.css")


LINKS = {
    "도면": ("erp_drawing_workbench.erp_drawing_workbench_detail", {"order_id": 7}, "/7"),
    "생산": ("erp_production_page.erp_production_home", {"order": 7}, "order=7"),
    "시공": ("erp_construction_page.erp_construction_dashboard", {"focus_order": 7}, "focus_order=7"),
    "AS": ("erp_as_page.erp_as_dashboard", {"focus_order": 7}, "focus_order=7"),
}


@pytest.mark.parametrize("endpoint,params,tail", LINKS.values(), ids=LINKS.keys())
def test_board_state_link_draws_the_same(app, endpoint, params, tail):
    state = {"title": "", "label": "진행 중", "link_endpoint": endpoint, "link_params": params, "link_label": "화면 열기"}
    values = _page(order=_order(board_state=state))
    old = _render(app, "orders/partials/order_detail_mobile_v2.html", values)
    new = _render(app, "order_detail/order_detail_mobile_v2.html", values)
    assert _take_files(_tokens(new)) == _take_files(_tokens(old))
    drawn = _tokens(new)
    links = [dict(drawn[at - 1][2])["href"] for at, token in enumerate(drawn) if token == ("text", "화면 열기")]
    assert len(links) == 1 and links[0].endswith(tail), links
