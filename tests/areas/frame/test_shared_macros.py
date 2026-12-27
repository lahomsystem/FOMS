"""여러 화면이 함께 쓰는 매크로: 옛 것과 새 것이 같은 값을 받아 글자까지 똑같이 그리는가."""
from __future__ import annotations

from collections.abc import Iterator
from itertools import product
from typing import Any

import pytest
from flask import render_template, render_template_string
from markupsafe import Markup

OLD_MARK, NEW_MARK = "partials/shared/channel_mark.html", "frame/pieces/channel_mark.html"
OLD_LIST, NEW_LIST = "partials/shared/foms_master_list.html", "frame/pieces/master_list.html"
OLD_PAGER, NEW_PAGER = "partials/shared/mobile_queue_pager.html", "frame/pieces/queue_pager.html"
OLD_CARD, NEW_CARD = "partials/shared/erp_mobile_queue_card_v2.html", "frame/pieces/queue_card.html"


def _same(source: str, old: str, new: str, **values: Any) -> str:
    """``source`` 의 ``PATH`` 자리에 옛 길과 새 길을 넣어 그리고 견준다."""
    before = render_template_string(source.replace("PATH", old), **values)
    after = render_template_string(source.replace("PATH", new), **values)
    assert after == before, values
    return after


# 판매채널 · 협력사 표시

SENT = {"pushed": True, "sent_at": "2026-10-31T05:13:00+00:00"}
PUSHES: list[Any] = [
    None,
    {},
    {"channeltalk_push": SENT},
    {"channeltalk_push_drawing": {**SENT, "stale_drawing_at": "2026-11-01T01:00:00+00:00"}},
    {"channeltalk_push": {**SENT, "push_count": 2}, "channeltalk_push_drawing": SENT},
    {"workflow": {"stage": "MEASURE"}, "partner_intake": {"measured_on": "2026-11-13"}},
    {"workflow": {"stage": "DRAWING"},
     "partner_intake": {"requested_construction": {"date": "2026-11-06", "time": "오후"}}},
]


def test_channel_and_partner_marks(app: Any) -> None:
    source = ("{% from 'PATH' import channel_mark, partner_mark, partner_push_marks %}"
              "[{{ channel_mark(c) }}|{{ partner_mark(p) }}|{{ partner_push_marks(sd) }}]")
    drawn = []
    with app.test_request_context("/"):
        for channel, partner, data in product([None, "NAVER", "OTHER"], [None, "", "한샘"], PUSHES):
            drawn.append(_same(source, OLD_MARK, NEW_MARK, c=channel, p=partner, sd=data))
    whole = "".join(drawn)
    for part in ("--naver", "협력사 · 한샘", "__check", "--stale", "--measure", "희망 시공", "[||]"):
        assert part in whole, part


# 태블릿 작업 목록

MASTER_CARDS = [
    {"order_id": 1, "title": "홍길동", "stage": "실측", "meta": "접수", "active": True, "detail_href": "/d/1",
     "edit_href": "/e/1", "phone": "010-1111-2222", "address": "서울", "manager": "김철수",
     "subtitle": "붙박이장", "schedule_label": "실측", "schedule_value": "11-13"},
    {"order_id": 2, "title": "이영희 <b>", "meta": "접수", "active": False, "detail_href": "/d/2",
     "edit_href": "", "phone": "", "address": None, "manager": "", "subtitle": "", "schedule_value": None},
]


@pytest.mark.parametrize("cards", [None, [], MASTER_CARDS[:1], MASTER_CARDS], ids=["none", "empty", "one", "two"])
def test_master_list(app: Any, cards: Any) -> None:
    values = {} if cards is None else {"master_cards": cards}
    with app.test_request_context("/"):
        assert render_template(NEW_LIST, **values) == render_template(OLD_LIST, **values)


# 쪽 번호

PAGES = [(page, total) for total in (None, 0, 1, 2, 3, 6, 10) for page in (1, 2, 3, 4, 5, 6, 8, 9, 10)
         if page <= max(total or 1, 1)]


def test_pager_with_base_url(app: Any) -> None:
    source = "{% from 'PATH' import render_mobile_pager %}{{ render_mobile_pager(url, query, page, total) }}"
    drawn = []
    with app.test_request_context("/"):
        for (page, total), query in product(PAGES, ["", None, "status=a&q=%ED%99%8D"]):
            drawn.append(_same(source, OLD_PAGER, NEW_PAGER, url="/erp/list", query=query, page=page, total=total))
    assert "is-current" in "".join(drawn) and "foms-mobile-pager__gap" in "".join(drawn)


@pytest.mark.parametrize("path", ["/erp/drawing", "/erp/drawing?page=3&q=홍&stage=a b", "/erp/drawing?q="])
def test_pager_keeping_the_query(app: Any, path: str) -> None:
    source = "{% from 'PATH' import render_mobile_pager_relative %}{{ render_mobile_pager_relative(page, total) }}"
    with app.test_request_context(path):
        for page, total in PAGES:
            _same(source, OLD_PAGER, NEW_PAGER, page=page, total=total)


# 주문 카드

CARD = ("{% from 'PATH' import render_queue_card_v2 %}"
        "{{ render_queue_card_v2(o, **args) }}")

QUEST = {"title": "실측", "approve_label": "도면 단계로 넘기기", "approve_confirm": "넘길까요?",
         "all_approved": False, "is_done": False, "can_assignee_approve": False,
         "approvable_teams": ["SALES"], "approval_mode": "team", "advances_stage": True,
         "approve_blocked": False, "approve_blocked_reason": "", "can_retransition": False,
         "retransition_label": "다시 넘기기", "retransition_confirm": "다시?", "done_label": "확인 완료"}
BOARD = {"kind": "production", "title": "", "link_label": "생산 보드 열기",
         "link_endpoint": "erp_production_page.erp_production_dashboard", "link_params": {}}
TO_DRAWING = {**BOARD, "title": "새 도면 확정 필요", "link_label": "도면 작업실 열기",
              "link_endpoint": "erp_drawing_workbench.erp_drawing_workbench_detail"}

BASE: dict[str, Any] = {"id": 7, "customer_name": "홍길동", "address": "서울 강남구 1", "phone": "010-1234 5678",
                        "alerts": {}, "structured_data": {}, "stage": "실측", "stage_code": "MEASURE"}
FULL: dict[str, Any] = {
    **BASE, "manager_name": "김철수", "manager_phone": "010-9999-0000", "stage_badge_modifier": "--measure",
    "stage_badge_label": "실측 대기", "remaining_construction_note": "잔여", "production_split_note": "분할",
    "item_done_visit_date": "2026-11-01", "is_on_hold": True, "has_open_defect": True,
    "drawing_badge": {"title": "수정 중", "label": "도면 수정"}, "channel_source": "NAVER", "partner_name": "한샘",
    "product_subtitle": "붙박이장", "role_assignees": {"measurement_assignee": "이영희", "drawing_assignee": "홍길동"},
    "structured_data": {"channeltalk_push": SENT,
                        "calls": [{"result": "no_answer", "at": "2026-11-03T10:00:00"}]},
}
ALERTS = ("urgent", "drawing_overdue", "measurement_d4", "construction_d3", "production_d2")


def _thumbs(count: int) -> list[dict[str, str]]:
    return [{"thumb": f"/t/{n}", "view": f"/v/{n}", **({"download": f"/d/{n}", "label": f"도면{n}"} if n % 2 else {})}
            for n in range(count)]


def _quests() -> Iterator[dict[str, Any]]:
    changes: list[dict[str, Any]] = [
        {}, {"title": ""}, {"approve_label": ""}, {"all_approved": True}, {"is_done": True},
        {"is_done": True, "can_retransition": True}, {"is_done": True, "can_retransition": True, "approve_blocked": True},
        {"approvable_teams": []}, {"approvable_teams": [], "can_assignee_approve": True},
        {"approval_mode": "assignee"}, {"advances_stage": False},
        {"advances_stage": False, "approve_blocked": True, "approve_blocked_reason": "도면 확인 전"},
        {"approve_blocked": True, "approve_blocked_reason": "도면 확인 전"},
    ]
    for change in changes:
        yield {**QUEST, **change}


def _actions() -> Iterator[dict[str, Any]]:
    plain = {"label": "완료", "icon": "fas fa-check", "data_action": "done", "button_class": "js-done"}
    badge = {"label": "처리됨", "badge_only": True, "icon": "fas fa-check", "button_class": "is-on"}
    bare = {"label": "하기", "disabled": True}
    yield {}
    yield {"task_action": plain}
    yield {"task_actions": [plain, badge, bare, {"label": "표시", "badge_only": True}]}
    yield {"task_actions": [], "task_action": plain}


def _orders() -> Iterator[dict[str, Any]]:
    yield BASE
    yield FULL
    yield {**FULL, "id": 0, "customer_name": "", "address": "-", "phone": "-", "manager_phone": "-"}
    yield {**BASE, "address": "", "phone": None, "stage": "", "stage_code": None, "structured_data": None}
    for key in ALERTS:
        yield {**BASE, "alerts": {key: True}}
    yield {**BASE, "alerts": dict.fromkeys(ALERTS, True)}
    yield {**BASE, "stage_code": "DRAWING"}
    yield {**FULL, "stage_code": "DRAWING"}
    yield {**BASE, "stage_code": None, "stage": "도면", "role_assignees": {}}
    yield {**BASE, "measurement_date": "2026-11-13", "construction_date": "2026-11-20"}
    yield {**BASE, "partner_name": "", "structured_data": {"channeltalk_push": SENT}}
    for result, at in (("connected", "2026-11-03T10:00"), ("callback", ""), ("connected", "2026-11-03"), ("schedule_confirmed", None), ("?", "11")):
        yield {**BASE, "structured_data": {"calls": [{"result": "x"}, {"result": result, "at": at}]}}
    for count, shown in ((0, 0), (1, 1), (5, 5), (6, 6), (7, 7), (9, 7), (3, 7)):
        yield {**BASE, "attachments_count": count, "attachment_preview_items": _thumbs(shown)}
        yield {**BASE, "attachments_count": count, "attachment_preview_urls": [f"/u/{n}" for n in range(shown)]}
        yield {**BASE, "attachments_count": count, "drawing_preview_only": True,
               "attachment_previews": [f"/p/{n}" for n in range(shown)]}
        yield {**BASE, "attachments_count": count}
    yield {**BASE, "attachments_count": 9, "drawing_preview_only": True, "attachment_preview_items": _thumbs(7)}
    for external, icon in product([True, False], ["fas fa-bolt", ""]):
        yield {**BASE, "risk_cta": {"tone": "warn", "href": "/r", "label": "확인", "external": external, "icon": icon}}


ARGS: list[dict[str, Any]] = [
    {},
    {"can_edit": True, "edit_return_to": "/erp/dashboard?a=1", "detail_return_to": "/back", "edit_label": "ERP 편집"},
    {"show_last_call": True, "badge_modifier": "--cs", "badge_text": "상담"},
    {"detail_slot": Markup("<p>더</p>"), "aux_slot": Markup("<p>곁</p>"),
     "address_note": "뒷문", "phone_note": "저녁에"},
    {"detail_slot": "  ", "aux_slot": ""},
]


def _cards() -> Iterator[tuple[dict[str, Any], dict[str, Any]]]:
    for order, args in product(_orders(), ARGS):
        yield order, args
    stages = (("MEASURE", "실측"), ("DRAWING", "도면"), ("PRODUCTION", "생산"))
    for quest, board, (code, name) in product(_quests(), [None, BOARD, TO_DRAWING], stages):
        order = {**BASE, "stage_code": code, "stage": name, "current_quest": quest, "board_state": board}
        yield order, {}
        yield order, {"can_edit": True}
    for board, (code, name) in product([None, BOARD, TO_DRAWING, {**TO_DRAWING, "title": ""}], stages):
        yield {**BASE, "stage_code": code, "stage": name, "board_state": board}, {}
    for actions, quest in product(_actions(), [None, QUEST, {**QUEST, "approve_blocked": True}]):
        yield {**BASE, "current_quest": quest}, actions
        yield {**BASE, "stage_code": "DRAWING", "current_quest": quest}, actions


@pytest.mark.parametrize("graft", [False, True], ids=["plain", "graft"])
def test_queue_card(app: Any, monkeypatch: pytest.MonkeyPatch, graft: bool) -> None:
    monkeypatch.setitem(app.jinja_env.globals, "graft_cell_slot", lambda cell: graft)
    app.jinja_env.cache.clear()  # 불러 둔 매크로는 처음의 전역 값을 쥐고 있다.
    with app.test_request_context("/"):
        whole = "".join(_same(CARD, OLD_CARD, NEW_CARD, o=order, args=args) for order, args in _cards())
    app.jinja_env.cache.clear()
    assert ("foms-graft-chip-row" in whole) is graft
    for part in ("quest-approve", "quest-retransition", "quest-done", "drawing-open", "foms-btn--warning",
                 "data-team=", "attach-more", "--gallery-only", "foms-lastcall-badge", "data-board-drawing-reason",
                 "data-quest-approve-blocked", "foms-channel-mark", "foms-partner-push", "risk-cta", ">전화</a>"):
        assert part in whole, part


# 이름과 값 한 줄

KV_ROWS: list[dict[str, Any]] = [
    {"label": "이름", "value": "홍길동"},
    {"label": "빈 값", "value": "", "muted": True},
    {"label": "전화", "value": "010-1111 2222", "tel_value": "010-1111 2222", "copy_value": "010-1111-2222"},
    {"label": "주소", "value": "서울\n1층", "map_query": "서울 1층", "pre_line": True, "tone": "warn"},
    {"label": "메일", "value": "a@example.com", "mail_value": "a@example.com"},
    {"label": "안쪽 링크", "value": "<b>", "href": "/a"},
    {"label": "바깥 링크", "value": "글", "href": "https://example.com/a?b=1&c=2", "href_label": "보기"},
]


def test_name_and_value_rows(app: Any) -> None:
    source = "{% from 'PATH' import foms_kv_row, foms_kv_list %}{{ foms_kv_list(rows) }}{{ foms_kv_row('가', '나') }}"
    with app.test_request_context("/"):
        drawn = _same(source, "macros/foms_kv.html", "frame/pieces/kv.html", rows=KV_ROWS)
    for part in ('href="tel:01011112222"', 'href="mailto:a@example.com"', ">열기<", ">보기<", 'target="_blank"',
                 'data-copy-value="010-1111-2222"', "정보 없음", "is-warn", "foms-kv-row__text--pre", "&lt;b&gt;"):
        assert part in drawn, part
