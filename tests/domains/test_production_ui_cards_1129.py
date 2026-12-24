"""생산 도면 카드 판 — UI 평가 남은 고침(2026-11-29): G2 · D10 판 순서 · G4 못 이은 장 품목 이름만 · D5 완료 글 칸 · G12 '도면 수정 중'.

- G2 · D10 (한 규칙): 막힌 카드(보류 · 도면 수정 중 · 검수 전 '… 미완료')는 미정 → 담당 → 완료 뒤 맨 뒤 한 묶음, 묶음 안은 주문 · 장 번호 순.
  대조군: 막힘 없는 판 순서(미정 → 담당 → 완료)는 그대로.
- G4: 도면과 품목을 못 이은 장은 품목 이름만(치수 · 색 없음). 대조군: 이은 장 · '도면 없음' 주문 카드 · PC 도면 목록 창 글은 그대로.
- D5: 누를 것 없는 완료 글 칸(span)만 테두리 · 바탕 없음 — [완료 취소] 줄 · 손 체크 칸은 그대로.
- G12: 영업 수정 요청 줄만 온 주문의 카드 표 = '도면 수정 중'. 대조군: 도면 재전달 · 섞인 줄은 지금 글, '바뀐 것' 줄 글은 '도면 수정요청' 그대로.
"""
from __future__ import annotations

import copy
import datetime
import re
from pathlib import Path

from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from foms.services.production.change_tag import REVISION_REQUEST_LABEL, REVISION_TAG, change_tag
from foms.services.production.part_board import card_item_parts, card_item_text, sort_cards
from foms.services.production.part_constants import PRODUCTION_PART_KEYS
from foms.services.production_change_alerts import _build_change_lists
from tests.domains.test_production_part_board import _board, _files, _mark, _order, _today, _user
from tests.support import production_words_factory as factory_words, production_words_work as work_words

ROOT = Path(__file__).resolve().parents[2]
PARTS_CSS = (ROOT / "static/css/contexts/production/parts.css").read_text(encoding="utf-8").replace("\r\n", "\n")


def _hold(order) -> None:
    sd = copy.deepcopy(order.structured_data)
    sd["production"] = {"hold": {"active": True, "reason": "자재 기다림"}}
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()


def _order_runs(cards: list[dict]) -> list[int]:
    """카드 줄의 주문 id 를 이어진 덩어리로 — 같은 주문이 두 덩어리로 갈라지면 같은 id 가 두 번 나온다."""
    runs: list[int] = []
    for card in cards:
        if not runs or runs[-1] != card["order_id"]:
            runs.append(card["order_id"])
    return runs


# --------------------------------------------------------------------------- #
# G2 · D10 — 막힌 카드는 맨 뒤 한 묶음
# --------------------------------------------------------------------------- #
def test_g2_d10_sort_puts_blocked_last_as_one_group() -> None:
    hold = {"kind": "hold"}
    cards = [{"state": "none", "order_pos": 0, "no": 1, "block": hold}, {"state": "none", "order_pos": 0, "no": 2, "block": hold},
             {"state": "none", "order_pos": 1, "no": 1}, {"state": "need", "order_pos": 1, "no": 2},
             {"state": "done", "order_pos": 1, "no": 3}, {"state": "need", "order_pos": 2, "no": 1, "block": {"kind": "revise"}},
             {"state": "none", "order_pos": 2, "no": 2}]
    got = [(c["order_pos"], c["no"]) for c in sort_cards(cards, "cut")]
    # 미정 → 담당 → 완료 → 막힘(보류 · 도면 수정 중 — 미정이든 담당이든), 막힘 묶음 안은 주문 · 장 번호 순
    assert got == [(1, 1), (2, 2), (1, 2), (1, 3), (0, 1), (0, 2), (2, 1)]
    pre = {"kind": "pre"}
    inspect = [{"state": "none", "order_pos": 0, "no": 1, "block": pre}, {"state": "done", "order_pos": 1, "no": 1},
               {"state": "none", "order_pos": 2, "no": 1}, {"state": "none", "order_pos": 0, "no": 2, "block": pre}]
    assert [(c["order_pos"], c["no"]) for c in sort_cards(inspect, "inspect")] == [(2, 1), (1, 1), (0, 1), (0, 2)]  # D10: 검수 전은 완료 뒤
    plain = [c for c in cards if not c.get("block")]  # 대조: 막힘 없는 판은 지금 순서 그대로
    assert [(c["order_pos"], c["no"]) for c in sort_cards(plain, "cut")] == [(1, 1), (2, 2), (1, 2), (1, 3)]


def test_g2_cut_board_hold_cards_after_held_and_done(app) -> None:
    admin, other = _user("정관리", role="ADMIN", team="CS"), _user("오재단", part="cut")
    held = _order("이겨울", _files("h1", 2))
    _hold(held)
    work = _order("정하늘", _files("w1", 3))
    _mark(work, "w1/d1.png", "cut", "NEED", picked=other)
    _mark(work, "w1/d2.png", "cut", "DONE", picked=other, done=other)
    cards = _today(_board(admin, "cut"))["cards"]
    assert [c["key"] for c in cards] == ["w1/d0.png", "w1/d1.png", "w1/d2.png", "h1/d0.png", "h1/d1.png"]
    assert [bool(c["block"]) for c in cards] == [False, False, False, True, True]


def test_d10_inspect_board_pre_blocked_last_with_hold_as_one_group(app) -> None:
    admin, cutter = _user("정관리", role="ADMIN", team="CS"), _user("김재단", part="cut")
    early = _order("윤봄", _files("p1", 2))  # 앞 파트 미완료 → 검수 전 막힘
    ready = _order("강단비", _files("r1", 1))
    finished = _order("서가을", _files("f1", 1))
    held = _order("이겨울", _files("h2", 1))
    _hold(held)
    for order, key in ((ready, "r1/d0.png"), (finished, "f1/d0.png")):
        for part in PRODUCTION_PART_KEYS[:-1]:
            _mark(order, key, part, "DONE", picked=cutter, done=cutter)
    _mark(finished, "f1/d0.png", "inspect", "DONE", picked=cutter, done=cutter)
    cards = _today(_board(admin, "inspect"))["cards"]
    keys = [c["key"] for c in cards]
    assert keys[:2] == ["r1/d0.png", "f1/d0.png"]  # 검수 할 수 있음 → 완료
    blocked = cards[2:]
    assert all(c["block"] for c in blocked) and {c["block"]["kind"] for c in blocked} == {"pre", "hold"}
    assert len(_order_runs(blocked)) == len({c["order_id"] for c in blocked}) == 2  # 막힘 한 묶음 · 주문끼리 붙음
    assert [(c["order_pos"], c["no"]) for c in blocked] == sorted((c["order_pos"], c["no"]) for c in blocked)
    assert early.id in {c["order_id"] for c in blocked}


# --------------------------------------------------------------------------- #
# G4 — 못 이은 장은 품목 이름만
# --------------------------------------------------------------------------- #
def test_g4_unlinked_sheet_shows_item_name_only() -> None:
    row = {"v3_product_label": "ㄱ자 붙박이장, 현관 신발장", "v3_spec_display": "W1560+1480 × D620", "v3_material": "포그그레이"}
    assert card_item_parts({}, {"key": "a.png"}, row) == ("ㄱ자 붙박이장, 현관 신발장", "", "")
    sd = {"items": [{"product_name": "ㄱ자 붙박이장", "spec_width": "1560+1480", "color": "포그그레이"},
                    {"product_name": "현관 신발장", "spec_width": "1200", "color": "화이트 무광"}]}
    assert card_item_parts(sd, {"key": "b.png", "item_uids": ["idx:1"]}, row) == ("현관 신발장", "W1200", "화이트 무광")  # 대조: 이은 장
    assert card_item_parts({}, {"key": "@order"}, row) == ("ㄱ자 붙박이장, 현관 신발장", "W1560+1480 × D620", "포그그레이")  # '도면 없음'
    assert card_item_text({}, {"key": "a.png"}, row) == ("ㄱ자 붙박이장, 현관 신발장", "W1560+1480 × D620")  # PC 도면 목록 창 그대로


def test_g4_board_card_item_text_unlinked_vs_linked(app) -> None:
    admin = _user("정관리", role="ADMIN", team="CS")
    items = [{"product_name": "ㄱ자 붙박이장", "spec_width": "1560", "color": "포그그레이"},
             {"product_name": "현관 신발장", "spec_width": "1200", "color": "화이트 무광"}]
    files = _files("g4", 2)
    files[1]["item_uids"] = ["idx:1"]
    _order("정하늘", files, items=items)
    cards = {c["key"]: c for c in _today(_board(admin, "cut"))["cards"]}
    assert (cards["g4/d0.png"]["item_label"], cards["g4/d0.png"]["item_spec"], cards["g4/d0.png"]["item_color"]) == \
        ("ㄱ자 붙박이장, 현관 신발장", "", "")
    assert (cards["g4/d1.png"]["item_label"], cards["g4/d1.png"]["item_spec"]) == ("현관 신발장", "W1200")


def test_g4_single_item_order_keeps_spec_and_color_on_unlinked_sheet(app) -> None:
    """사장님 답 53 "품목 하나면 치수 그대로" — 품목이 하나뿐인 주문은 못 이은 장도 G4 전 꼴(치수 · 색 · 이름). 대조: 품목 둘 = 이름만."""
    row = {"v3_product_label": "안방 붙박이장", "v3_spec_display": "W3000 × D620", "v3_material": "포그그레이"}
    one = {"items": [{"product_name": "안방 붙박이장", "spec_width": "3000", "spec_depth": "620", "color": "포그그레이"}]}
    assert card_item_parts(one, {"key": "a.png"}, row) == ("안방 붙박이장", "W3000 × D620", "포그그레이")
    two = {"items": [*one["items"], {"product_name": "현관 신발장", "spec_width": "1200"}]}
    assert card_item_parts(two, {"key": "a.png"}, row) == ("안방 붙박이장", "", "")
    admin = _user("정관리", role="ADMIN", team="CS")
    _order("바다", _files("g4one", 2), items=[{"product_name": "안방 붙박이장", "spec_width": "3000", "color": "포그그레이"}])
    for card in _today(_board(admin, "cut"))["cards"]:  # 두 장 모두 못 이었지만 품목이 하나 → 치수 · 색 그대로
        assert (card["item_label"], card["item_spec"], card["item_color"]) == ("안방 붙박이장", "W3000", "포그그레이")


# --------------------------------------------------------------------------- #
# D5 — 완료 글 칸은 글만
# --------------------------------------------------------------------------- #
def test_d5_done_text_cell_has_no_border_or_fill() -> None:
    rule = ".pp-actbox > span.fph-wi.pp-st-done, .pp-actbox > span.fph-wi.pp-st-done:hover { background: transparent; border-color: transparent; }"
    assert rule in PARTS_CSS
    assert PARTS_CSS.index(rule) > PARTS_CSS.index(".fph-wi.pp-st-done:hover {")  # 바탕 · 테두리 칸 규칙 뒤(같은 특이도에도 이긴다)
    # 대조: [완료 취소] 줄(div) · 손 체크(button) 꼴 규칙은 그대로
    assert ".fph-wi.pp-st-done { background: var(--fph-done-50); border-color: var(--fph-done-300); color: var(--fph-done-800); }" in PARTS_CSS
    tpl = (ROOT / "templates/production/partials/home_parts.html").read_text(encoding="utf-8")
    assert re.search(r'<span class="fph-wi pp-act pp-st-\{\{ c\.state \}\}', tpl)  # 완료 글 칸 = span(누를 것 없음)
    assert '<div class="fph-wi pp-act pp-undo-row pp-st-{{ c.state }} pp-only-done">' in tpl


# --------------------------------------------------------------------------- #
# G12 — 영업 수정 요청만 온 주문 = '도면 수정 중'
# --------------------------------------------------------------------------- #
def _dth_alerts(*entries: dict) -> list[dict]:
    alerts, _history = _build_change_lists([], {"drawing_transfer_history": list(entries)}, None, None)
    return alerts


def test_g12_revision_request_only_reads_drawing_revising() -> None:
    at = (datetime.datetime(2026, 11, 29, 3, 0, 0)).strftime("%Y-%m-%d %H:%M:%S")
    request = {"action": "REQUEST_REVISION", "at": at, "by_user_name": "이시영", "note": "상판 깊이 고쳐 주세요"}
    resend = {"action": "TRANSFER", "transferred_at": at, "by_user_name": "김도면"}
    only = _dth_alerts(request)
    assert [a["label"] for a in only] == [REVISION_REQUEST_LABEL] == ["도면 수정 요청"]  # '바뀐 것' 줄 글 = 단추 글(D6 ④)
    assert change_tag(only) == REVISION_TAG == work_words.REVISING_TAG
    assert change_tag(_dth_alerts(request, request)) == work_words.REVISING_TAG
    assert change_tag(_dth_alerts(resend)) == factory_words.DRAWING_CHANGED  # 대조: 새 도면이 온 줄
    assert change_tag(_dth_alerts(request, resend)) == factory_words.DRAWING_CHANGED  # 대조: 섞이면 바뀐 것 이름(같은 이름은 한 번 — D6 ②)
    assert change_tag([{"kind": "drawing"}]) == factory_words.DRAWING_CHANGED and change_tag([]) == ""
