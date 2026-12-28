"""생산 탭 글 맞춤(사장님 2026-11-26 답 여덟) — 글자 그대로 고정.

- 판 머리 칸 이름: 파트 계정 '내 작업', 반장 · 보기만 '작업 중'(모두의 장을 세는 화면).
- 저장이 안 됐을 때: '오류:' 머리 · 숫자 없음, 서버 글 그대로, 글 없는 409 는 한 문장. 다시 받으라는 말 = "[다시 받기]를 눌러 주세요."
- 누른 뒤 알림 = 누른 단추 말 그대로, 0장이면 안 띄움.
- [제작 시작 취소](창 [닫기]) · 영업 담당 '영업' · 도면팀 '도면 담당 없음' · 주문은 '건/주문' · 도면 칸 창 [닫기] · [불량 알리기].
"""
from __future__ import annotations

import ast
import json
import re
from datetime import timedelta
from pathlib import Path

from db import db_session
from foms.services.datetime_kst import get_today_kst, now_utc_naive
from foms.services.production.part_constants import PART_ASSEMBLE, PART_CUT, PRODUCTION_PART_KEYS
from foms.services.production.pc_sheet import state_word
from foms.services.production.pc_view import _step_cells
from models import OrderEvent, ProductionPartMark
from tests.support import production_words_work as work_words
from tests.support import production_words_factory as factory_words, production_words_home as home_words
from tests.support.asset_urls import entry_chain
from tests.support.node_check_runners import run_node_check
from tests.support.production_find import card_of
from tests.support.production_home_render import cohort, home_pages, day_md, seeded  # noqa: F401  틀을 그린 화면(준비물)
from tests.support.production_open_home import open_home
from tests.support.production_open_sheet import open_sheet
from tests.support.production_orders import lead, plain_order, put_mark, worker
from tests.support.production_part_claim_seed import BULK, login, make_order, mark
from tests.support.production_roles import FIRST_WORK, LAST_WORK, label

ROOT = Path(__file__).resolve().parents[2]
JS = ROOT / "static" / "js" / "production"
TPL = ROOT / "templates" / "production"
PART_BUTTONS = ROOT / "tests/support/production_multi_holder_node_checks.js"
REQUEST_COUNTS = ROOT / "tests/support/production_request_counts_node_checks.js"
SHEET_BUTTONS = ROOT / "tests/support/production_sheet_confirm_node_checks.js"
STALE = "다른 사람이 먼저 바꿨어요. [다시 받기]를 눌러 주세요."


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _saved(tmp_path: Path, html: str) -> Path:
    """그린 화면을 파일로 적는다 — 단추를 눌러 보는 Node 도구가 읽는다."""
    page = tmp_path / "page.html"
    page.write_text(html, encoding="utf-8")
    return page


def _pressed(client, who, order, j: int, action: str, seen: str) -> dict:
    """``who`` 가 재단 도면 한 장을 누른 진짜 서버 답."""
    login(client, who)
    resp = mark(client, order, j, PART_CUT, action, seen)
    assert resp.status_code == 200, resp.get_json()
    return resp.get_json()


def test_board_head_tab_name_follows_the_viewer():
    parts = _read(TPL / "partials" / "home_parts.html")
    assert "{{ '내 작업' if pb.mine else '작업 중' }} <small data-pp-count=\"need\">" in parts
    viewer = _read(JS / "foms-production-parts-viewer.js")
    assert "' 도면이 없어요.'" in viewer and "'작업 필요 도면이 없어요.'" not in viewer  # 빈 글도 칸 이름을 따른다


def test_failed_save_text_has_no_error_head_or_status_number():
    # 폰 공정 창(foms-production-steps.js)은 2026-11-27 옛 생산 보드와 함께 지웠다.
    for name in ("foms-production-home-steps.js", "foms-production-home.js", "foms-production-sheet-page.js"):
        src = _read(JS / name)
        assert "'오류: '" not in src and "'HTTP '" not in src, name
        assert "res.status === 409 ? '" + STALE + "' : ''" in src, name
    for name in ("foms-production-home-steps.js", "foms-production-home.js", "foms-production-sheet-page.js"):
        assert "result.message || '처리하지 못했어요'" in _read(JS / name), name


def test_reload_instruction_is_one_sentence_on_board_refusals():
    from foms.services.orders.drawing_fix_requests import INVALID_STAGE, MESSAGES  # noqa: PLC0415
    from foms.services.production import factory_scope, part_mark_rules, part_mark_write  # noqa: PLC0415

    tail = "[다시 받기]를 눌러 주세요."
    texts = [part_mark_rules.STALE_MESSAGE, part_mark_rules.NEW_STALE_MESSAGE, part_mark_write.NOT_CURRENT_MESSAGE,
             part_mark_write.NOT_IN_PRODUCTION_MESSAGE, factory_scope.other_factory_message(2), MESSAGES[INVALID_STAGE]]
    for text in texts:
        assert text.endswith(tail) and "위 [다시 받기]" not in text and "다시 받아 주세요" not in text, text


def test_toast_says_what_was_pressed_and_stays_quiet_for_zero(client, cohort, tmp_path):
    """재단 [시작] · [기본] 한 장씩과 [남은 N장 모두 기본]을 눌러 알림 글을 본다. 나머지 알림은 다른 시험이 눌러서 지킨다.

    - 완료 · 취소: test_production_multi_holder_fixes.py::test_lead_half_done_card_has_own_undo_row_and_js_sends_check_and_self_target ·
      test_production_direct_done_undo_1127.py::test_js_cut_undo_window_unseen_cell_and_counts
    - 같이 작업: test_production_part_named_buttons_1127.py::test_js_redraw_windows_and_notices_follow_the_button
    - 담당 바꾸기: test_production_multi_holder_board.py::test_lead_window_join_and_swap_follow_who_can_be_picked
    - 조립 없음: test_production_assemble_none_screen_1128.py::test_js_assemble_none_windows_and_toasts
    """
    kim, order = worker(PART_CUT), make_order(4)
    page = _saved(tmp_path, open_home(client, kim, day="none"))
    start = _pressed(client, kim, order, 3, "take", "none")
    one = _pressed(client, kim, order, 0, "basic", "none")
    rest = {"part": PART_CUT, "seen": "none", "items": [{"order_id": order.id, "drawing_key": k} for k in order.keys[1:3]]}
    first, again = (client.post(BULK, json=rest).get_json() for _ in range(2))  # 둘째 답 = 이미 다 기본이라 바뀐 장이 없다
    assert [m["changed"] for m in again["data"]["applied"]] == [False, False] and not again["data"]["skipped"]
    out = run_node_check(PART_BUTTONS, page, [
        {"do": "click", "key": order.keys[3], "act": "take"}, {"do": "run"},
        {"do": "click", "key": order.keys[0], "act": "basic"}, {"do": "run"}, {"do": "bulk"}, {"do": "run"}], posts=[start, one, first])
    assert [(o["sent"], o["status"]) for o in out[1::2]] == [
        (1, "재단 시작했어요"), (1, "기본으로 처리했어요"), (1, "2장 기본으로 했어요")]
    quiet = run_node_check(PART_BUTTONS, page, [{"do": "bulk"}, {"do": "run"}], posts=[again])[1]
    assert (quiet["sent"], quiet["modal"]["hidden"], quiet["status"]) == (1, True, "")  # 0장이면 안 띄운다


def test_production_cancel_button_and_dialog_words():
    for path in (TPL / "sheet.html",):  # 옆 시트(tablet_sheet.html)는 2026-11-27 지움
        html = _read(path)
        assert ('data-tablet-sheet-action="production-cancel" data-order-id="{{ order.id }}">'
                + work_words.START_ORDER + ' 취소</button>') in html, path.name
    sheets = _read(ROOT / "static" / "js" / "foms" / "tablet-domain-sheets.js")
    assert f'actionLabel: "{work_words.START_ORDER} 취소",' in sheets and 'cancelLabel: "닫기",' in sheets
    assert 'if (btn) btn.textContent = text || "취소";' in sheets  # 다른 사유 창은 열 때마다 [취소]로 되돌린다
    assert sheets.count("setReasonCloseText(") == 3  # 정의 1 + 부르는 곳 2(되돌리기 창 · 보류 창)


def test_owner_words_for_people_orders_dialogs_and_defect(home_pages):
    from foms.services.production.drawing_arrival import BLOCKER_LABELS  # noqa: PLC0415
    from foms.services.production.pc_sheet import START_NOTE  # noqa: PLC0415

    assert BLOCKER_LABELS["no_owner"] == "도면 담당 없음"
    assert START_NOTE == work_words.FIRST_SHEET_STARTS
    for name in ("steps", "steps_extra"):  # 그린 화면 — 작은 창 스위치 끔 · 켬 두 단추 다
        assert "</svg>불량 알리기</button>" in home_pages["ko"][name]


def test_part_board_counts_orders_and_its_window_closes_with_close(client, cohort, tmp_path):
    """파트 판 머리와 제작 완료 묶음은 '집'이 아니라 건 · 주문으로 세고, 확인 창은 [닫기]로 닫는다. 첫 도면이면 제작 시작도 같이 된다고 알린다."""
    first, _finished = plain_order(started=False), plain_order(stage="CONSTRUCTION")
    html = open_home(client, worker(LAST_WORK))
    assert re.findall(r'<h2 class="fph-pane__h">.*?<small>(.*?)</small></h2>', html)[0] == "출고 2건 · 도면 나온 1건"
    assert "제작 완료 1 <small>파트 일이 끝난 주문</small>" in re.findall(r'<h3 class="fph-pane__g">(.*?)</h3>', html)
    page = _saved(tmp_path, open_home(client, worker(FIRST_WORK)))
    for board in (html, page.read_text(encoding="utf-8")):
        assert "</small>" in board and not re.search(r"집\s*</small>", board)
        assert re.findall(r"data-pp-modal-close>(.*?)</button>", board) == ["닫기"]
    opened = run_node_check(PART_BUTTONS, page, [{"do": "click", "key": first.keys[0], "act": "take"}])[0]["modal"]
    assert (opened["close"], opened["body"]) == ("닫기", work_words.FIRST_SHEET_STARTS)


def test_top_tab_is_named_for_what_it_counts():
    body = _read(TPL / "partials" / "home_body.html")
    assert f">{home_words.TAB_REMAINING} <" in body and ">내 공정 <" not in body  # 반장 혼자 할 일이 아니라 공장 전체의 남은 공정


def test_change_tag_names_what_changed():
    """표에 적는 말. 표가 화면에 서는 자리와 차례는 test_production_restart_card_build_tag_1202.py 가 그린 화면으로 지킨다 —
    보통 줄 = test_change_tags_sit_on_the_install_day_line, 다시 시작 카드 = test_restart_card_keeps_build_date_tag."""
    from foms.services.production.change_tag import change_tag  # noqa: PLC0415

    assert change_tag([{"kind": "construction_date"}]) == factory_words.INSTALL_DAY_CHANGED
    assert change_tag([{"kind": "drawing"}]) == factory_words.DRAWING_CHANGED and change_tag([{"kind": "factory"}]) == factory_words.FACTORY_CHANGED
    assert change_tag([{"kind": "construction_date"}, {"kind": "drawing"}]) == "시공일 · 도면 바뀜"  # D6 ② — "외 1건" 대신 이름
    assert change_tag([{"kind": "drawing"}, {"kind": "drawing"}, {"kind": "factory"}]) == "도면 · 공장 바뀜"  # 같은 이름은 한 번
    assert change_tag([{"kind": "something_new"}]) == "바뀜" and change_tag([]) == "" and change_tag(None) == ""


def test_lead_picker_title_is_one_line_and_short_notices():
    modal = _read(JS / "foms-production-parts-modal.js")
    assert "return names + ' ' + (at ? at + '부터 ' : '') + '작업 중';" in modal
    assert "title: heldTitle(card, holder), line: '', run: ''" in modal
    crew = _read(JS / "foms-production-parts-crew.js")
    assert "title: cr.d || !M.heldTitle ? cr.who + ' 작업 중' : M.heldTitle(card, cr.who), line: ''" in crew
    assert "alert.hidden = !line;" in modal  # 빈 띠를 안 남긴다(창 목록 줄 — 11-28 parts.js 에서 parts-modal.js 로 옮김)
    assert "{{ pp.hidden }}장이 더 있어요. [찾기]에서 손님 이름으로 찾아 주세요." in _read(TPL / "partials" / "home_parts.html")
    assert "'detail': '만들던 것은 멈춰 주세요'" in _read(ROOT / "foms" / "services" / "production_home_read_model.py")


def test_sheet_drawing_caption_uses_item_name_not_file_name(monkeypatch):
    from foms.services import production_sheet_view as view  # noqa: PLC0415

    files = [{"key": "a", "filename": "가람_도면1.png", "view_url": "/v/a", "item_uids": ["idx:0"]},
             {"key": "b", "filename": "가람_도면2.png", "view_url": "/v/b"}]
    monkeypatch.setattr(view, "resolve_final_drawing_files", lambda sd: files)
    out = view._prod_sheet_drawing_files({"items": [{"product_name": "거실장"}]})
    assert [(f["label"], f["title"]) for f in out] == [("가람_도면1.png", "거실장"), ("가람_도면2.png", "")]  # 못 이으면 제목 없음
    sheet = _read(TPL / "sheet.html")
    assert "도면 {{ _imgs[0].no or 1 }} / {{ order.day_total or _imgs | length }}{% if _imgs[0].title %} · {{ _imgs[0].title }}{% endif %}</p>" in sheet
    assert 'data-foms-sheet-dwg-title="{{ f.title }}"' in sheet
    page = _read(JS / "foms-production-sheet-page.js")
    assert "(title ? ' · ' + title : '')" in page and "(label ? ' · ' + label : '')" not in page


def test_empty_day_shows_only_none_word(home_pages):
    strip = _read(TPL / "partials" / "home_date.html")
    assert ("{% if d.total or d.show_day %}<b>{{ d.make }}</b><small> / {{ d.whole }}</small>{% endif %}{% if d.tags %}"
            '<small class="fph-sd__ld">{% for t in d.tags %}') in strip  # 작은 글은 숫자 밖(취소만 있는 빈 날도 '취소 1')  # 12-01 '상차 1 시공 1 취소 1'(test_production_rail_build_split_1201)
    days = dict(re.findall(r"<b>(\d+/\d+)</b><small>([^<]*)</small>", home_pages["ko"]["date"]))  # 그린 날짜 띠
    assert any(sub.endswith(" · 없음") for sub in days.values())  # 주문 없는 날 = '… · 없음'
    assert not days[day_md(1)].endswith("없음") and not days[day_md(4)].endswith("없음")  # 주문 있는 날엔 없다
    # 작은 글 조각 사이는 빈칸 하나 · 꼬리('포함') 없음(사장님 2026-12-01 "글을 줄여 한 줄로")
    assert "{% if not loop.first %} {% endif %}" in strip and "t.tail" not in strip and "{% if not loop.first %} · {% endif %}" not in strip  # '없음'이 보이는 날 = 숫자를 뺀 날(같은 조건)


def test_undo_button_is_named_after_its_done_button(client, cohort, tmp_path):
    """카드의 되돌리기 단추 · 누르면 뜨는 창 · 창의 실행 단추가 모두 완료 단추와 짝이 되는 말이다.

    반장이 바로 완료한 장의 창은 test_production_direct_done_undo_1127.py::test_js_cut_undo_window_unseen_cell_and_counts 가,
    [조립 없음 취소]는 test_production_assemble_none_screen_1128.py 가 지킨다.
    """
    kim, boss, order = worker(PART_CUT, name="김재단"), lead(name="박반장"), make_order(4)
    for who, j, action, seen in ((kim, 0, "take", "none"), (boss, 0, "join", "need"), (kim, 0, "done", "need"),  # 도면 1 = 김재단 몫만 완료
                                 (kim, 1, "take", "none"), (boss, 1, "join", "need"), (boss, 1, "done", "need"),  # 도면 2 = 박반장 몫만 완료
                                 (kim, 2, "take", "none"), (kim, 2, "done", "need"), (kim, 3, "basic", "none")):  # 도면 3 = 완료 · 4 = 기본
        _pressed(client, who, order, j, action, seen)
    undo, ask = f"{label(PART_CUT)} {work_words.UNDO_DONE}", f"{label(PART_CUT)} 완료를 취소할까요?"
    half, basic = f"{label(PART_CUT)} 1/2 완료 → 작업 중", ("기본을 취소할까요?", "기본 → 미정", "기본 취소")
    done = work_words.done(PART_CUT)
    for who, part, windows in (
            (kim, None, {0: (ask, f"{half} · 김재단", undo), 2: (ask, f"{done} → 작업 중 · 김재단", undo), 3: basic}),
            (boss, PART_CUT, {1: (ask, f"{half} · 박반장", undo), 2: (ask, f"{done} → 김재단 작업 중", undo), 3: basic})):
        html = open_home(client, who, part=part, day="none")
        for j, (_title, _line, run) in windows.items():  # 서버가 그린 단추
            assert re.findall(r'data-pp-act="undo">([^<]*)</button>', card_of(html, order, j)) == [run], (who.name, j)
        steps = [s for j in windows for s in ({"do": "click", "key": order.keys[j], "act": "undo"}, {"do": "close"})]
        out = run_node_check(PART_BUTTONS, _saved(tmp_path, html), [{"do": "parity"}, *steps])
        assert out[0]["diffs"] == [], who.name  # 판이 다시 그린 카드 = 서버가 그린 카드(단추 글까지)
        assert [(m["title"], m["line"], m["run"]["text"]) for m in (o["modal"] for o in out[1::2])] == list(windows.values()), who.name


def test_hold_reason_reads_the_same_on_every_screen(home_pages):
    """사장님 2026-11-26 — 보류 사유는 "보류 · 자재 기다림" 한 꼴(도면 칸 · 남은 공정 판 · 작업 시트 · PC 줄). 해제 확인 창은 그대로."""
    panel = _read(TPL / "partials" / "home_step_panel.html")
    assert "</svg>보류 · 자재</b></div>" in home_pages["ko"]["steps"] and "보류 사유" not in panel  # 그린 화면(사유 '자재')
    assert "보류 · <strong>{{ order.hold_reason }}</strong>" in _read(TPL / "sheet.html")
    pc = _read(TPL / "partials" / "home_pc_macros.html")
    assert pc.count("보류{% if r.pc_hold_reason %} · {{ r.pc_hold_reason }}{% endif %}") == 2 and "보류 중" not in pc
    css = _read(ROOT / "static/css/contexts/production/home.css")
    assert ".fph-sp__hold b svg { flex: none; }" in css and "word-break: keep-all; overflow-wrap: anywhere; }" in css  # 긴 사유 두 줄


def test_sheet_done_cell_says_where_it_was_done():
    assert "<small>작업 시트에서 완료</small>" in _read(TPL / "partials" / "home_parts.html")
    assert "el('small', '', '작업 시트에서 완료')" in _read(JS / "foms-production-parts-claim.js")
    assert '"note": "작업 시트에서 완료" if state == "hand"' in _read(ROOT / "foms/services/production/pc_sheet.py")


def test_title_name_style_lives_in_the_always_loaded_stylesheet():
    """제목의 이름(파트 계정 · 반장)은 어느 탭이든 — parts.css 는 도면 판에서만 실리므로 꾸밈은 home.css."""
    assert ".foms-prod-home__me {" in _read(ROOT / "static/css/contexts/production/home.css")
    assert ".foms-prod-home__me" not in _read(ROOT / "static/css/contexts/production/parts.css")
    home = _read(ROOT / "foms/web/production/home.py")
    assert "'part_title': _home_title(mode, user, board, name) if surface else None," in home
    assert "return ('반장', name) if mode == VIEW_SUB else None" in home


def test_request_modal_close_and_server_refusals_use_current_button_names():
    """[도면 수정 요청] 창 왼쪽 단추 = [닫기] · 서버 거절 글 셋은 옛 [되돌리기] 대신 [OO 완료 취소]."""
    overlays = _read(TPL / "partials" / "home_parts_overlays.html")
    assert "data-pp-rq-close>닫기</button>" in overlays
    assert "data-pp-rq-close>취소</button>" not in overlays
    for name, path in (("JOIN_DONE_MESSAGE", "part_mark_rules.py"), ("RELEASE_AFTER_DONE_MESSAGE", "part_mark_rules.py"),
                       ("STEP_SET_BY_CARDS_MESSAGE", "part_mark_gates.py")):
        line = next(x for x in _read(ROOT / "foms/services/production" / path).splitlines() if x.startswith(name + " ="))
        assert "[되돌리기]" not in line, name
        assert "[{label} 완료 취소]" in line, name


def test_basic_and_step_undo_buttons_are_paired_names():
    """사장님 2026-11-26 가 "둘 다 맞추기" — 기본 무르기 = [기본 취소], '남은 공정' 띠 = [<공정> 완료 취소]."""
    assert "'되돌리기'" not in _read(JS / "foms-production-parts.js")  # 알림은 규칙(…취소 → 했어요)으로 "기본 취소했어요"
    steps = _read(JS / "foms-production-home-steps.js")
    assert f"btn.textContent = u.busy ? '취소하는 중…' : u.label + ' {work_words.UNDO_DONE}';" in steps
    assert "u.error = '취소하지 못했어요. ' + failText(result);" in steps
    assert "G.api.setStatus('취소했어요. ' + u.name + ' — 다시 ' + u.label + ' 줄로 가요')" in steps
    assert "msg.textContent = u.error || (u.name + ' ' + u.label + ' 완료');" in steps  # 띠 글은 그대로


def test_confirm_and_pc_state_words_say_working_but_audit_keeps_need(client, cohort, tmp_path):
    """사장님 2026-11-26 나 "화면 글만 '작업 중'으로" — 확인 창 · 빈 이름 자리 · PC 상태 칸. 감사 글은 "작업 필요" 그대로.
    완료를 되돌리는 창의 "→ 작업 중 · 이름"은 test_undo_button_is_named_after_its_done_button 이 본다."""
    kim, boss, order = worker(PART_CUT, name="김재단"), lead(name="박반장"), make_order(4)
    for who, j, action, seen in ((kim, 0, "take", "none"), (kim, 1, "take", "none"), (boss, 1, "join", "need"),
                                 (kim, 3, "take", "none")):  # 도면 1 혼자 · 2 둘이 · 3 미정 · 4 = 누가 하는지 이름이 비었다
        _pressed(client, who, order, j, action, seen)
    db_session.query(ProductionPartMark).filter_by(order_id=order.id, drawing_key=order.keys[3], part=PART_CUT).update(
        {"picked_by_user_id": None, "picked_by_name": None, "holders": None})
    db_session.commit()
    done, plans = work_words.done(PART_CUT), []
    for who, board, windows, head in (
            (kim, {"tab": "mine"}, {(0, "done"): f"작업 중 → {done} · 김재단", (1, "done"): f"작업 중 → {label(PART_CUT)} 1/2 완료 · 김재단"}, None),
            (kim, {"day": "none"}, {(2, "take"): "미정 → 작업 중 · 김재단"}, "다른 사람 작업 중"),
            (boss, {"part": PART_CUT, "day": "none"}, {(2, "take"): "미정 → 작업 중 · 박반장", (2, "check"): f"미정 → {done} · 박반장",
                               (0, "check"): f"작업 중 → {done} · 박반장"}, "작업 중")):
        html = open_home(client, who, **board)
        steps = [{"do": "plan", "key": order.keys[j], "act": act} for j, act in windows]
        *asked, drawn = run_node_check(PART_BUTTONS, _saved(tmp_path, html), [*steps, {"do": "parity"}])
        assert [o["plan"]["line"] for o in asked] == list(windows.values()) and drawn["diffs"] == [], (who.name, board, drawn["diffs"])
        plans += [o["plan"] for o in asked]
        if head:  # 이름이 비면 — 판이 다시 그려도 같은 말(위 diffs)
            assert re.findall(r'class="pp-held__who"><b>([^<]*)</b>', card_of(html, order, 3)) == [head], who.name
    for board, j, act, seen, who, first, now in (  # 창을 연 사이 — 박반장이 먼저 시작했다 / 다른 태블릿에서 시작을 취소했다
            ({"day": "none"}, 2, "basic", "none", boss, "take", "박반장 작업 중"), ({"tab": "mine"}, 0, "done", "need", kim, "release", "담당 미정")):
        page = _saved(tmp_path, open_home(client, kim, **board))
        _pressed(client, who, order, j, first, seen)
        login(client, kim)
        late = mark(client, order, j, PART_CUT, act, seen)
        lost = run_node_check(PART_BUTTONS, page, [{"do": "click", "key": order.keys[j], "act": act}, {"do": "run"}],
                              posts=[{"__status": late.status_code, "body": late.get_json()}])[1]["modal"]
        assert (late.status_code, lost["line"]) == (409, f"지금: {now}")
        plans.append(lost)
    assert "작업 필요" not in json.dumps(plans, ensure_ascii=False)
    assert state_word(PART_CUT, "need", None) == work_words.WORKING  # PC 상태 칸
    assert 'else "작업 필요"' in _read(ROOT / "foms/services/production/part_mark_notes.py")  # 감사 낱말은 그대로


def _unseen_counts(html):
    """판 머리 글과 일괄 단추에 적힌 장수."""
    head = re.search(r'<span class="pp-unseen" data-pp-unseen-text="(\d+)">(.*?)</span>', html)
    return re.sub(r"<[^>]+>", "", head.group(2)), re.search(r'<span data-pp-count="unseen">(\d+)</span>', html).group(1)


def test_unseen_text_and_bulk_button_count_the_same_cards(client, cohort, tmp_path):  # noqa: F811
    """사장님 2026-11-26 다 "두 숫자를 같게" — '안 본 도면 N장'과 일괄 단추가 늘 같은 장을 센다.

    막힌 장(보류 · 도면 고치는 중)과 도면이 없는 주문의 카드는 둘 다 빼고 센다. 누르거나 도면 수정을 요청해 수가 바뀔 때도 같다.
    """
    order, held = make_order(3), make_order(2, extra={"production": {"hold": {"active": True, "reason": "자재 기다림"}}})
    make_order(0)  # 도면이 없는 주문 — 조립 판에 '도면 없음' 카드 한 장
    cutter, assembler = worker(PART_CUT), worker(PART_ASSEMBLE)
    for who, part in ((cutter, PART_CUT), (assembler, PART_ASSEMBLE)):
        put_mark(order, 2, part, "BASIC", who)
        put_mark(held, 1, part, "BASIC", who)
    cut, assemble = (open_home(client, who, day="none") for who in (cutter, assembler))
    assert _unseen_counts(cut) == ("안 본 도면 2장", "2") and _unseen_counts(assemble) == ("미정 도면 2장", "2")

    login(client, cutter)
    undo = mark(client, held, 1, PART_CUT, "undo", "basic").get_json()
    basic = mark(client, order, 0, PART_CUT, "basic", "none").get_json()
    look = [{"do": "head"}, {"do": "bulkword"}]
    out = run_node_check(PART_BUTTONS, _saved(tmp_path, cut), [
        {"do": "click", "key": held.keys[1], "act": "undo"}, {"do": "run"}, *look,   # 보류 장의 '기본'을 풀어도 그대로
        {"do": "click", "key": order.keys[0], "act": "basic"}, {"do": "run"}, *look], posts=[undo, basic])
    assert [(out[i]["text"], out[i + 1]["count"]) for i in (2, 6)] == [("안 본 도면 2장", "2"), ("안 본 도면 1장", "1")]

    out = run_node_check(REQUEST_COUNTS, _saved(tmp_path, assemble), [{"key": order.keys[j], "no": j + 1} for j in (2, 0, 1)])
    assert out == [{"head": "미정 도면 2장", "count": "2", "hidden": False, "all_hidden": False},  # 이미 정한 장은 안 줄어든다
                   {"head": "미정 도면 1장", "count": "1", "hidden": False, "all_hidden": True},
                   {"head": "미정 도면 없어요", "count": "0", "hidden": True, "all_hidden": False}]


def test_other_part_words_are_mijeong_and_working():
    """사장님 2026-11-26 가 — 도면 칸 아래 다른 파트 줄: 손 안 댄 것은 파트 구분 없이 "미정", 시작한 것은 "작업 중"(완료 · 기본 그대로)."""
    board = _read(ROOT / "foms/services/production/part_board.py")
    assert 'words = {**_OTHER_WORDS, "basic": basic_word(part, short=True)} if part in BASIC_ALLOWED_PARTS else _OTHER_WORDS' in board
    assert '_OTHER_WORDS = {"done": "완료", "need": "작업 중", "none": "미정"}' in board


def test_new_sheet_says_edit_make_not_remake():
    """사장님 2026-11-26 나 — 새 작업 시트(sheet.html)의 배지 · 사유 줄은 "수정 제작"."""
    sheet = _read(TPL / "sheet.html")
    assert ">수정 제작{% if order.rework_count %} {{ order.rework_count }}회{% endif %}</span>" in sheet
    assert ">수정 제작{% if order.rework_count %} {{ order.rework_count }}회{% endif %} 사유 <strong>" in sheet
    assert "재제작{% if" not in sheet


def _said(tmp_path: Path, html: str, *steps: dict) -> list[dict]:
    """작업 시트 단추를 차례로 눌러 그때마다 인터넷 기본 창 · 알림에 들어간 글과 보낸 요청을 받는다(앱 창 JS 는 싣지 않는다)."""
    return run_node_check(SHEET_BUTTONS, _saved(tmp_path, html), list(steps), scripts=["static/js/foms/tablet-domain-sheets.js"], cohort=False)


def _button(action: str, order, *replies: list, **more) -> dict:
    return {"sel": f'[data-tablet-sheet-action="{action}"][data-order-id="{order.id}"]', "replies": replies, **more}


def test_big_button_default_dialog_texts_match_production_buttons(client, tmp_path):
    """사장님 2026-11-26 다 — 큰 단추 인터넷 기본 창 글: 묻는 글은 해요체, 시공일이 둘이면 그 안내를, 보류 중이면 보류라는 말을 앞에 붙인다."""
    boss = lead()
    first, second = get_today_kst() + timedelta(days=1), get_today_kst() + timedelta(days=9)
    wait = plain_order(started=False)
    making = plain_order(done=PRODUCTION_PART_KEYS, extra={"schedule": {"construction": {"date": f"{first}, {second}"}}})
    saved, held = [200, {"success": True, "data": {}}], {"success": False, "code": "HOLD_ACTIVE", "message": "보류 중"}
    start, = _said(tmp_path, open_sheet(client, boss, wait), _button("production-start", wait, saved))
    assert start == {"confirm": ["제작을 시작할까요?"], "alert": [], "sent": [[f"/api/orders/{wait.id}/production/start", {}]]}
    done, why, no_why = _said(
        tmp_path, open_sheet(client, boss, making), _button("production-complete", making, saved),
        _button("production-complete", making, [409, {**held, "hold": {"reason": "자재 기다림"}}], saved),
        _button("production-complete", making, [409, held], saved))
    ask = (f"제작을 완료할까요?\n\n시공일이 {first.month}/{first.day} · {second.month}/{second.day} 두 번이에요. 제품이 모두 제작됐나요?")
    url = f"/api/orders/{making.id}/production/complete"
    assert done == {"confirm": [ask], "alert": [], "sent": [[url, {}]]}
    twice = [[url, {}], [url, {"release_hold": True}]]
    assert why == {"confirm": [ask, "보류 중인 주문이에요 (사유: 자재 기다림)\n보류를 해제하고 진행할까요?"], "alert": [], "sent": twice}
    assert no_why == {"confirm": [ask, "보류 중인 주문이에요\n보류를 해제하고 진행할까요?"], "alert": [], "sent": twice}


def test_big_button_failure_alert_is_the_server_text_only(client, tmp_path):
    """실패 알림은 서버 글만("오류:" 머리 없음), 서버 글이 비면 한 문장. 사유 창을 못 불러오면 새로고침하라고 한다. 출고 저장 글은 그대로."""
    order = plain_order()
    db_session.add_all([  # 생산에 들어온 뒤 시공일이 바뀌었다 — 작업 시트에 [확인했어요]가 선다
        OrderEvent(order_id=order.id, event_type="CUSTOMER_CONFIRMED", payload={"from": "CONFIRM", "to": "PRODUCTION"},
                   created_at=now_utc_naive() - timedelta(days=9)),
        OrderEvent(order_id=order.id, event_type="CONSTRUCTION_DATE_CHANGED", payload={"from": "2026-11-10", "to": "2026-11-12"},
                   created_at=now_utc_naive() - timedelta(hours=1))])
    db_session.commit()
    said, empty = [400, {"success": False, "message": "도면이 바뀌어서 막았어요."}], [400, {"success": False}]
    held = open_sheet(client, lead(), plain_order(extra={"production": {"hold": {"active": True, "reason": "자재"}}}))
    held_button = {"sel": '[data-tablet-sheet-action="production-hold"][data-hold-active="1"]'}
    ack = {"sel": f'[data-kanban-action="change-ack"][data-order-id="{order.id}"]'}
    out = _said(tmp_path, open_sheet(client, lead(), order),
                _button("production-complete", order, said), _button("production-complete", order, empty),
                _button("production-complete", order, empty, retry={"ok": False, "data": {"message": "관리자도 못 해요."}}),
                _button("production-complete", order, empty, retry={"ok": False, "data": {}}),
                {**ack, "replies": [said]}, {**ack, "replies": [empty]},
                _button("production-cancel", order), _button("production-hold", order))
    out += _said(tmp_path, held, {**held_button, "replies": [said]}, {**held_button, "replies": [empty]})
    server, blank = "도면이 바뀌어서 막았어요.", "처리하지 못했어요"
    no_sheet = "사유 입력 창을 불러오지 못했어요. 새로고침한 뒤 다시 시도해 주세요."
    assert [x["alert"] for x in out] == [[server], [blank], ["관리자도 못 해요."], [blank], [server], [blank], [no_sheet], [no_sheet],
                                         [server], [blank]]
    assert [len(x["sent"]) for x in out] == [1, 1, 1, 1, 1, 1, 0, 0, 1, 1]
    js = _read(ROOT / "static/js/foms/tablet-domain-sheets.js")
    assert 'window.alert("오류: " + (data.message || "저장 실패"));' in js  # 출고 저장 글은 그대로
    assert "js/foms/tablet-domain-sheets.js" in entry_chain("shipment-entry")


def _py_strings(path: Path) -> str:
    """파이썬 파일의 글자열 상수만(독스트링 · 주석 빼고) — 코드 설명 속 '도면 고치는 중'은 개념 이름이라 남겨도 된다."""
    tree = ast.parse(_read(path))
    docs = {id(n.body[0].value) for n in ast.walk(tree)
            if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n.body
            and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant)}
    return "\n".join(n.value for n in ast.walk(tree)
                     if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs)


def test_production_screen_says_drawing_fix_in_progress_like_the_sheet_badge(client, cohort):
    """사장님 2026-11-26 "도면 수정 중"으로 — 태블릿 '남은 공정' 줄의 빨간 표와 단추 자리도 작업 시트 배지와 같은 말."""
    order = plain_order(extra={"drawing_status": "RETURNED"})
    steps = open_home(client, lead(), tab="steps", order=order)
    row = steps.split(f'data-foms-home-qrow="{order.id}"')[1]
    assert re.findall(r'<span class="(fph-qr__hold\w*)">(.*?)</span>', row) == [
        ("fph-qr__holdtag", work_words.REVISING_TAG), ("fph-qr__hold", work_words.REVISING_TAG)]
    assert "고치는 중" not in steps


def test_no_pan_word_loading_text_and_replaced_label_say_drawing(home_pages):
    """사장님 2026-11-26 2 — '판'이라는 말 빼기: 받는 중 글 · 바뀐 도면 칸 "전 도면"(코드 주석 · 독스트링은 그대로)."""
    js = _read(JS / "foms-production-home-steppane.js")
    steps = _read(TPL / "partials" / "home_steps.html")
    assert "var LOAD_TEXT = '받는 중이에요…';" in js and "판을 받는 중" not in js + steps
    assert 'data-foms-step-wait-text>받는 중이에요…</p>' in home_pages["ko"]["steps"]  # 그린 화면
    assert "foms-production-home-steppane.js') }}" in _read(TPL / "partials" / "home_early.html")
    board = _py_strings(ROOT / "foms" / "services" / "production" / "part_board.py")
    assert "옛 도면" in board.splitlines() and "전 판" not in board and "전 도면" not in board  # D6 ③ "옛 도면으로 재단 완료(김재단)"


def test_card_start_note_says_drawing_work_start():
    """사장님 2026-11-26 3 — 첫 도면 카드 맡기로 열린 회차의 단계 기록 · 감사 글: "제작 시작 (도면 작업 시작)"."""
    run = _py_strings(ROOT / "foms" / "services" / "production" / "start_run.py")
    assert f"{work_words.START_ORDER} (도면 작업 시작)" in run.splitlines() and "도면 작업 시작" in run.splitlines()
    assert "첫 맡기" not in run


def test_factory_request_notice_uses_the_reject_notice_voice_and_numbers():
    """사장님 2026-11-26 4 — 접수 알림은 반려 알림과 한 말투("접수됐어요" · "대상: 도면 2 · 3"), 사진 큼 글도 "너무 커요"."""
    from foms.services.orders.drawing_fix_requests import request_message
    assert request_message(5801, "정하늘", [2], "높이") == "주문 #5801 (정하늘) 공장 도면 수정 요청이 접수됐어요. 대상: 도면 2. 사유: 높이"
    assert request_message(5801, "", [2, 3], "높이") == "주문 #5801 공장 도면 수정 요청이 접수됐어요. 대상: 도면 2 · 3. 사유: 높이"
    req = _read(JS / "foms-production-drawing-request.js")
    assert "tooBig: '사진이 너무 커요. 크기를 줄여 올려 주세요.'" in req and "너무 큽니다" not in req
    assert "foms-production-drawing-request.js') }}" in _read(TPL / "partials" / "home_scripts.html")


def test_pc_step_cell_not_started_says_mijeong():
    """PC 공정 칸 — 안 한 칸 '아직' → '미정' · 마우스 글 '엣지 · 미정' · '조립 · 지금 여기'(사장님 2026-11-27 "'미정'으로 맞추기")."""
    steps = [{"key": "cut", "label": label("cut"), "done": True, "by": "김재단", "at_label": "11/21 09:12"},
             {"key": "assembly", "label": label("assemble"), "now": True}, {"key": "edge", "label": label("edge")}]
    got = [(c["tip"], c["cell"]) for c in _step_cells({"home_steps": steps})]
    assert got == [(f"{work_words.done('cut')} · 김재단 · 11/21 09:12", "김재단 11/21"), (f"{label('assemble')} · 지금 여기", "지금 여기"), (f"{label('edge')} · 미정", "미정")]
