"""생산 바탕의 글 바꾸기와 날짜 셈이 옛 코드와 같은 답을 내는지 견준다."""
from __future__ import annotations

import copy
import datetime
from importlib import import_module
from types import SimpleNamespace

import pytest

TODAY = datetime.date(2027, 3, 10)
WAIT = {"dw_wait": {"alert_line": "알림 보냄 11/23 (월) 저녁 5:00", "state": "x"}, "construction_label": "12/5 (토)"}


def _both(module: str):
    """``(옛 모듈, 새 모듈)``."""
    return (import_module(f"foms.services.production.{module}"),
            import_module(f"foms.areas.production_base.service.{module}"))


CALLS = [
    ("as_shown_drawings", "_day", ("9999-12-31T23:00:00",)),
    ("as_shown_drawings", "_day", (None,)),
    ("as_shown_drawings", "_day", ("2027-03-01T20:00:00",)),
    ("as_shown_drawings", "_gone_by", ({}, [], None)),
    ("changed_after_made", "_utc", (None,)),
    ("changed_after_made", "_utc", ("모름",)),
    ("changed_after_made", "_utc", ("2027-03-01T10:00:00",)),
    ("changed_after_made", "_utc", ("2027-03-01T10:00:00+09:00",)),
    ("lang", "script_words", ("ko",)),
    ("lang", "script_words", ("en",)),
    ("lang", "_part_item", ("엣지 1장",)),
    ("lang", "_part_item", ("재단(기본)",)),
    ("lang", "_part_item", ("재단(홍길동)",)),
    ("lang", "_part_item", ("재단(홍길동 · 기본) 2장",)),
    ("lang", "_part_item", ("홍길동",)),
    ("lang", "_slot_value", ("parts", "엣지 1장 · 재단 2장")),
    ("lang", "_slot_value", ("day", "내일")),
    ("lang", "_slot_value", ("day", "모르는 날")),
    ("lang", "_slot_value", ("day", "모르는 날 · 내일")),
    ("lang", "tr_html", ("<b>완료</b>", "ko")),
    ("lang_reply", "detail_words", ("고객 변심(색 다름) · 기타 · 홍길동 옷장", "item_cancel")),
    ("lang_reply", "_cancel_reason", ("기타(일정)",)),
    ("lang_reply", "_cancel_reason", ("다른 까닭",)),
    ("lang_row", "rel_words", ("3일 지남",)),
    ("lang_row", "rel_words", ("D-3",)),
    ("lang_row", "localize_row", ({"v3_product_label": "품목 없음"}, TODAY)),
    ("lang_sheet", "alert_words", (None,)),
    ("lang_sheet", "alert_words", ("보낸 알림 없음",)),
    ("lang_sheet", "alert_words", ("알림 보냄 11/23 (월) 아침 8:02",)),
    ("lang_sheet", "_md_words", (None,)),
    ("lang_sheet", "_md_words", ("미정",)),
    ("lang_sheet", "_md_words", ("12/5 (토)",)),
    ("lang_tabs", "localize_tab_row", ({"revise_block": {"kind": "a", "text": "도면 수정 중", "why": ""},
                                        "step_block": {"kind": "b", "text": "재단 미완료", "why": "조립 미완료"}}, TODAY)),
    ("part_constants", "production_part_label", (None,)),
    ("part_constants", "production_part_label", ("cut",)),
    ("part_constants", "production_part_label", ("모름",)),
    ("steps", "production_complete_ready", ({},)),
    ("steps", "production_complete_ready", ({"production": {"steps": [{"key": "cut", "done": True}]}},)),
    ("steps", "production_complete_block_body", ({},)),
    ("ship_dates", "build_only_days", ({"schedule": {"construction": {"date": "2027-03-12"}}},)),
]


def _call(module, name: str, args: tuple):
    func = getattr(module, name)
    keywords = {"regional": True, "loading_date": "2027-03-11"} if name == "build_only_days" else {}
    return func(*copy.deepcopy(args), **keywords)


@pytest.mark.parametrize("case", CALLS, ids=lambda case: f"{case[0]}.{case[1]}")
def test_same_answer_as_old_code(case: tuple) -> None:
    module, name, args = case
    old, new = _both(module)
    assert _call(new, name, args) == _call(old, name, args)


def test_english_sheet_alert_line_matches_old_code() -> None:
    old, new = _both("lang_sheet")
    old_sheet, new_sheet = copy.deepcopy(WAIT), copy.deepcopy(WAIT)
    old.localize_sheet(old_sheet, {})
    new.localize_sheet(new_sheet, {})
    assert new_sheet == old_sheet
    assert new_sheet["dw_wait"]["alert_line"].startswith("Alert sent")


@pytest.mark.parametrize("target", [5, None])
def test_manager_release_of_missing_or_unchosen_person_matches_old_code(target) -> None:
    old, new = _both("part_mark_decide")
    crew = ({"uid": 1, "name": "홍길동"}, {"uid": 2, "name": "김철수"})
    decisions = []
    for module in (old, new):
        snap = module.MarkSnapshot(state="NEED", crew=crew, part="cut")
        got = module.decide_mark(snap, action="release", seen="need", actor_id=99, admin=True,
                                 target_uid=target, label="재단", now=datetime.datetime(2027, 3, 10, 1, 0))
        decisions.append((got.kind, got.code, got.message, got.status))
    assert decisions[1] == decisions[0]


def test_order_without_drawings_is_listed_apart_like_old_code() -> None:
    old, new = _both("part_board")
    pane = {"key": "d0", "make_rows": [{"id": 1, "structured_data": {}}], "wait_rows": [], "total": 1}
    ctx = {"files": {1: []}, "factory": 1, "scene": False, "part": "cut", "mine": 0}
    got = new.build_pane_board(copy.deepcopy(pane), {}, ctx)
    assert got == old.build_pane_board(copy.deepcopy(pane), {}, ctx)
    assert got["no_drawing_rows"] == pane["make_rows"]


def test_person_without_production_access_gets_no_board_like_old_code() -> None:
    old, new = _both("part_board")
    user = SimpleNamespace(id=1, role="VIEWER", team="", name="이영희", username="viewer", is_active=False)
    assert old.build_part_board(None, user, {"panes": []}) is None
    assert new.build_part_board(None, user, {"panes": []}) is None


@pytest.mark.parametrize("name", ["김철수", ""])
@pytest.mark.parametrize("state", ["BASIC", "NEED", "DONE"])
def test_previous_drawing_word_matches_old_code(state: str, name: str) -> None:
    old, new = _both("part_board")
    row = SimpleNamespace(state=state, part="cut", picked_by_user_id=None, picked_by_name="", done_by_user_id=1,
                          done_by_name=name, updated_by_user_id=1, done_at=None, basic_at=None, crew=None)
    assert new._prev_word(row) == old._prev_word(row)


@pytest.mark.parametrize("need_keys,stage,changed,want", [
    ((), "생산", (), False),
    (("a.png",), "제작완료", ("b.png",), True),
])
def test_made_verdict_for_a_date_group_matches_old_code(need_keys, stage, changed, want) -> None:
    old, new = _both("sheet_split")
    answers = []
    for module in (old, new):
        dates = import_module(module.__name__.rsplit(".", 1)[0] + ".date_groups")
        group = dates.DateGroup(day="2027-03-12", uids=("u1",), keys=need_keys, names=("옷장",),
                                need_keys=need_keys, last=True)
        answers.append(module._is_made({}, [], [group], "2027-03-12", stage, changed))
    assert answers == [want, want]
