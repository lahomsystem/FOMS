"""생산 파트 도면 카드 읽기 모델(``foms/services/production/part_board.py``) — 설계서 §15.6 · D48 · D56 · D57(P15-3).

지금 첫 화면 길(``build_production_home`` → ``production_home_days``)을 그대로 지나 판을 만든다 — 날짜 묶음 · 만들 것 줄
순서를 다시 쓰는지까지 본다. 대조군: 남이 맡은 장은 내 '작업 필요' 숫자에 안 들어감 · 시트 신원 없는 파일 · 다른 시트의
옛 줄은 바뀐 도면 짝이 아님 · 도면·컨펌 기다림 주문은 카드가 아님.
"""
from __future__ import annotations

import datetime
from itertools import count

import pytest
from werkzeug.security import generate_password_hash

from db import db_session
from foms.services.datetime_kst import get_today_kst, now_utc_naive
from foms.services.production.part_board import (
    PART_BOARD_CARD_CAP,
    build_part_board,
    card_counts,
    other_part_word,
    replaced_info,
    sort_cards,
)
from foms.services.production.part_constants import PART_ASSEMBLE, PART_CUT, PART_EDGE, PART_INSPECT, WORK_PART_KEYS
from foms.services.production_home_days import production_home_days
from foms.services.production_home_read_model import build_production_home
from models import Order, ProductionPartMark, User
from tests.support import production_words_work as work_words
from tests.support.production_orders import lead, plain_order, put_mark, user_of, worker
from tests.support.production_roles import FIRST_WORK, LAST_WORK, NEXT_WORK, label
from tests.support.query_count import count_queries as _count

#: 보기만 하는 공정. 묶음의 첫 값을 꺼내 쓰면 그 묶음이 비었을 때 파일이 통째로 안 읽혀서 상수를 바로 쓴다.
LOOK = PART_EDGE


def _worker(name: str, part: str | None = FIRST_WORK, **account) -> User:
    """판 함수에 바로 넣을 계정 줄. ``part=None`` 이면 맡은 공정이 없다."""
    return user_of(worker(part, name=name, **account))


def _plain(sheets: int = 1, *, day: int = 1, extra: dict | None = None, **order):
    """제작 전 주문(기본 내일 시공). 공정 칸이 아직 없는 주문도 판이 그려야 해서 ``production`` 값을 비운다."""
    return plain_order(sheets, day=day, started=False, extra={"production": None, **(extra or {})}, **order)


# 아래 _files · _order · _mark 는 이 파일에서는 쓰지 않는다(_user 는 누가 어떤 방식으로 보나 시험 하나만 쓴다). 다른 생산 시험 파일이 빌려 가므로 그대로 둔다.
_seq = count(1)


def _user(name: str, *, team: str = "PRODUCTION", role: str = "STAFF", part: str | None = None, lead: bool | None = None) -> User:
    user = User(username=f"pb_{next(_seq)}", password=generate_password_hash("x"), role=role, team=team, name=name,
                is_active=True, production_part=part, production_lead=lead)
    db_session.add(user)
    db_session.commit()
    return user


def _files(prefix: str, n: int, *, sheet: bool = False) -> list[dict]:
    return [{"key": f"{prefix}/d{j}.png", "filename": f"d{j}.png", **({"sheet_id": f"{prefix}-s{j}"} if sheet else {})}
            for j in range(n)]


def _order(name: str, files: list[dict], *, stage: str = "PRODUCTION", day: int = 1, items: list | None = None) -> Order:
    """시공일 = 오늘 + ``day``(기본 내일 — 날짜 탭이 처음 여는 장, 띠의 날 줄은 내일부터, 사장님 2026-11-25)."""
    when = (get_today_kst() + datetime.timedelta(days=day)).isoformat()
    sd = {"workflow": {"stage": stage}, "parties": {"customer": {"name": name}}, "schedule": {"construction": {"date": when}},
          "items": items or [{"product_name": "거실장", "spec_width": "3100"}], "drawing_current_files": files}
    order = Order(received_date=when, customer_name=name, phone="010-0000-0000", address="서울", product="거실장",
                  status=stage, is_erp_order=True, erp_stage_code=stage, erp_construction_date=when, structured_data=sd)
    db_session.add(order)
    db_session.commit()
    return order


def _mark(order: Order, key: str, part: str, state: str, *, picked: User | None = None, done: User | None = None,
          sheet_id: str | None = None) -> None:
    db_session.add(ProductionPartMark(
        order_id=order.id, drawing_key=key, part=part, state=state, sheet_id=sheet_id,
        picked_by_user_id=picked.id if picked else None, picked_by_name=picked.name if picked else None,
        done_by_user_id=done.id if done else None, done_by_name=done.name if done else None,
        updated_by_user_id=(done or picked).id if (done or picked) else None, updated_at=now_utc_naive(),
    ))
    db_session.commit()


def _board(user: User, part: str | None = None, *, keep_mine: bool = False) -> dict:
    """``keep_mine`` = 내 카드를 판에서 빼지 않은 판(카드 dict 만 보는 단언 — 빼는 규칙은 test_production_flow_read)."""
    rows, stats = build_production_home(db_session, user)
    days = production_home_days(rows, get_today_kst(), None, past_hidden=stats["past_hidden"])
    if keep_mine:
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr("foms.services.production.part_board.goes_to_mine_tab", lambda card, ctx: False)
            return build_part_board(db_session, user, days, part=part)
    return build_part_board(db_session, user, days, part=part)


def _today(board: dict) -> dict:
    """처음 여는 장(내일)의 판."""
    return board["panes"][_tomorrow()]


def _tomorrow() -> str:
    return (get_today_kst() + datetime.timedelta(days=1)).isoformat()


def _card(pane: dict, key: str) -> dict:
    return next(c for c in pane["cards"] if c["key"] == key)


# --------------------------------------------------------------------------- #
# 낱말 · 상태별 카드
# --------------------------------------------------------------------------- #
def test_other_part_words_cut_has_basic_others_say_not_yet():
    assert [other_part_word("cut", s)["word"] for s in ("done", "basic", "need", "none")] == ["완료", "기본", "작업 중", "미정"]  # '끝' → '완료'(multi-holder K4)
    assert [other_part_word("assemble", s)["word"] for s in ("done", "need", "none")] == ["완료", "작업 중", "미정"]
    assert other_part_word("edge", "none") == {"part": "edge", "label": "엣지", "word": "미정", "tone": "none"}


def test_cards_carry_state_names_badges_and_other_part_line(app):
    # [기본]은 재단에만 있는 상태라 이 시험은 재단 · 조립 · 검수를 이름으로 고른다.
    me, park = _worker("김재단", PART_CUT), _worker("박재단", PART_CUT)
    edge_man = _worker("최엣지", LOOK)
    order = _plain(4, name="한빛")
    d0, d1, d2, d3 = order.keys
    put_mark(order, 0, PART_CUT, "NEED", me)
    put_mark(order, 1, PART_CUT, "NEED", park)
    put_mark(order, 2, PART_CUT, "BASIC", park)
    put_mark(order, 0, LOOK, "DONE", edge_man)
    put_mark(order, 0, PART_ASSEMBLE, "NEED", edge_man)

    board = _board(me)
    assert (board["mode"], board["part"], board["part_label"], board["mine"]) == ("part", PART_CUT, label(PART_CUT), True)
    pane = _today(board)
    # 내가 담은 카드(d0)는 판에서 빠져 '내 공정' 탭으로 간다(2026-11-28 흐름 답 2) — 남이 담은 · 끝난 · 안 본 카드는 그대로
    assert pane["mine_out"] == 1 and d0 not in {c["key"] for c in pane["cards"]}
    taken, basic, fresh = (_card(pane, key) for key in (d1, d2, d3))
    mine = _card(_today(_board(me, keep_mine=True)), d0)  # 같은 카드 dict('내 공정' 탭이 같은 build_card 로 만든다)
    assert (mine["state"], mine["badge"], mine["picked_by_name"], mine["picked_by_me"]) == ("need", "need", "김재단", True)
    assert (taken["state"], taken["badge"], taken["taken_by_other"]) == ("need", "taken", True)
    assert (basic["state"], basic["badge"], basic["done_by_name"]) == ("basic", "basic", "박재단")
    assert (fresh["state"], fresh["badge"]) == ("none", None)  # 안 봄 = 배지 없음(D52)
    assert [(o["label"], o["word"]) for o in mine["others"]] == [(label(PART_ASSEMBLE), work_words.WORKING), (label(PART_INSPECT), work_words.NOBODY)]  # 옛 엣지 완료 줄은 보기만이라 안 그린다(2026-12-10)
    assert (mine["no"], mine["of"], mine["customer_name"], mine["order_id"]) == (1, 4, "한빛", order.id)

    # 엣지 계정이 보면 재단 줄 낱말이 '미정 · 기본 · 작업 중' 으로 선다(그 밖 파트는 '기본' 낱말이 없다).
    edge_pane = _today(_board(edge_man))
    assert [o["word"] for o in _card(edge_pane, d3)["others"]] == [work_words.NOBODY, work_words.NOBODY, work_words.NOBODY]
    assert _card(edge_pane, d2)["others"][WORK_PART_KEYS.index(PART_CUT)]["word"] == work_words.BASIC
    assert _card(edge_pane, d0)["state"] == "done"


def test_item_label_follows_item_uids_else_big_line(app):
    me = _worker("김재단")
    uid_a, uid_b = "11111111-1111-4111-8111-111111111111", "22222222-2222-4222-8222-222222222222"  # 서버 uid 꼴(36자)
    items = [{"uid": uid_a, "product_name": "붙박이장", "spec_width": "2400"},
             {"uid": uid_b, "product_name": "신발장", "spec_width": "900", "spec_height": "1200"}]
    files = [{"key": "o2/a.png", "item_uids": [uid_b]}, {"key": "o2/b.png"}]
    _plain(0, name="이음", extra={"items": items, "drawing_current_files": files})
    pane = _today(_board(me))
    linked, plain = _card(pane, "o2/a.png"), _card(pane, "o2/b.png")
    assert (linked["item_label"], linked["item_spec"]) == ("신발장", "W900 × H1200")
    assert (plain["item_label"], plain["item_spec"]) == ("붙박이장, 신발장", "")  # 지금 큰 줄 글 — 품목 이름만(UI 평가 G4, 2026-11-29)


# --------------------------------------------------------------------------- #
# 칸 숫자 — 내 것 / 전체 · 안 본 수
# --------------------------------------------------------------------------- #
def test_counts_are_mine_for_part_account_and_whole_part_for_admin_and_readonly(app):
    # 볼 공정을 안 고른 관리자 · 읽기 전용 판은 늘 재단이다(첫 작업 공정이라서가 아니라 앱이 재단으로 정해 둠).
    me, park = _worker("김재단", PART_CUT), _worker("박재단", PART_CUT)
    order = _plain(6, name="한빛")
    put_mark(order, 0, PART_CUT, "NEED", me)
    put_mark(order, 1, PART_CUT, "NEED", park)
    put_mark(order, 2, PART_CUT, "DONE", me)
    put_mark(order, 3, PART_CUT, "BASIC", me)
    put_mark(order, 4, PART_CUT, "DONE", park)

    mine = _today(_board(me))
    # 내가 담은 장(d0)은 판 밖('내 공정' 탭 — 2026-11-28 흐름) → 전체 도면 5 · 작업 필요 0. 남이 맡은 · 남이 끝낸 장은 내 숫자 밖(대조군)
    assert mine["counts"] == {"all": 5, "need": 0, "done": 2, "unseen": 1, "left": 2} and mine["mine_out"] == 1  # 남은 = d1 · d5(12-01 답 100)
    assert _today(_board(park))["counts"] == {"all": 5, "need": 0, "done": 1, "unseen": 1, "left": 2}  # 남은 = d0 · d5

    admin = _worker("관리자", None, team="CS", role="ADMIN")
    readonly = _worker("영업", None, team="SALES")
    for viewer in (admin, readonly):
        board = _board(viewer)
        assert board["mine"] is False and board["part"] == PART_CUT
        assert _today(board)["counts"] == {"all": 6, "need": 2, "done": 3, "unseen": 1, "left": 3}  # left 는 셈만(칩은 '전체 도면')
        assert _today(board)["mine_out"] == 0  # 반장 · 관리자 · 읽기 전용 판은 아무것도 안 빠진다(답 19)
    assert _board(admin)["writable"] is True and _board(readonly)["writable"] is False
    assert all(c["badge"] != "taken" for c in _today(_board(readonly))["cards"])  # '맡음'은 파트 계정 말


def test_part_account_ignores_requested_part_admin_and_readonly_pick(app):
    me = _worker("김재단")
    _plain(name="한빛")
    assert _board(me, part="assemble")["part"] == "cut"
    assert _board(_user("관리자", team="PRODUCTION", role="ADMIN", part="cut"), part="inspect")["mode"] == "admin"
    assert _board(_user("영업", team="SALES"), part="edge")["part"] == "edge"
    assert _board(_user("영업2", team="SALES"), part="paint")["part"] == "cut"  # 모르는 파트 → 재단
    assert _board(_user("반장", team="PRODUCTION", lead=True))["mode"] == "sub"  # 반장 = 대신(2026-11-23 §4-12 · 승인 때 고친 것 5)
    assert _board(_user("보기", team="PRODUCTION"))["mode"] == "readonly"  # 파트도 반장도 아닌 생산팀 = 보기만
    assert _board(_user("도면", team="DRAWING"))["mode"] == "readonly"  # 2026-11-21 보는 팀(설계서 production-pc-viewer §9-1)
    assert _board(_user("팀없음", team=None))["mode"] == "readonly"  # 팀 없는 직원 = 보기만(설계서 옛 생산 보드 없애기 §4)
    assert _board(_user("다른팀", team="WAREHOUSE")) is None  # 첫 화면을 못 보는 사람(목록 밖 팀 글자)


# --------------------------------------------------------------------------- #
# 바뀐 도면(D56)
# --------------------------------------------------------------------------- #
def test_replaced_drawing_pairs_by_sheet_id_only(app):
    me = _worker("김재단")
    files = [{"key": "o5/new-a.png", "sheet_id": "S-A"}, {"key": "o5/direct-new.png"}, {"key": "o5/new-c.png", "sheet_id": "S-C"}]
    order = _plain(0, name="바뀜", extra={"drawing_current_files": files})
    put_mark(order, "o5/old-a.png", FIRST_WORK, "DONE", me, sheet_id="S-A")  # 같은 시트 옛 판
    put_mark(order, "o5/old-a.png", NEXT_WORK, "NEED", me, sheet_id="S-A")
    put_mark(order, "o5/direct-old.png", FIRST_WORK, "DONE", me)  # 직접 올린 파일 — 신원 없음
    put_mark(order, "o5/old-x.png", FIRST_WORK, "DONE", me, sheet_id="S-X")  # 다른 시트(대조군)

    pane = _today(_board(me))
    new_a = _card(pane, "o5/new-a.png")
    assert new_a["state"] == "none"  # 새 판은 안 봄부터
    assert new_a["replaced"]["label"] == work_words.old_done(FIRST_WORK, "김재단")
    assert new_a["replaced"]["prev"] == {FIRST_WORK: {"state": "done", "name": "김재단"},
                                         NEXT_WORK: {"state": "need", "name": "김재단"}}
    assert _card(pane, "o5/direct-new.png")["replaced"] is None
    assert _card(pane, "o5/new-c.png")["replaced"] is None

    edge_view = _today(_board(_worker("최엣지", LOOK)))
    assert _card(edge_view, "o5/new-a.png")["replaced"]["label"] == "바뀐 도면"  # 엣지 옛 진행 없음 — 짝만
    assert _card(_today(_board(_worker("이조립", NEXT_WORK))), "o5/new-a.png")["replaced"]["label"] == \
        f"옛 도면으로 {label(NEXT_WORK)} 중(김재단)"


# --------------------------------------------------------------------------- #
# 정렬 · 캡 · 기다림
# --------------------------------------------------------------------------- #
def test_cut_puts_unseen_first_then_order_and_sheet_others_keep_order(app):
    me, edge = _worker("김재단"), _worker("최엣지", LOOK)
    first = _plain(3, name="앞집")
    second = _plain(2, name="뒷집")
    put_mark(first, 0, FIRST_WORK, "DONE", me)
    put_mark(first, 2, FIRST_WORK, "NEED", me)
    put_mark(second, 1, FIRST_WORK, "BASIC", me)

    rows, _stats = build_production_home(db_session, me)
    days = production_home_days(rows, get_today_kst(), None)
    make_ids = [r["id"] for r in next(p for p in days["panes"] if p["key"] == _tomorrow())["make_rows"]]
    pane = _today(build_part_board(db_session, me, days))
    order_of = {oid: pos for pos, oid in enumerate(make_ids)}  # 주문 순서 = 지금 만들 것 줄 순서
    assert all(c["order_pos"] == order_of[c["order_id"]] for c in pane["cards"])
    keys = [c["key"] for c in pane["cards"]]
    # 2026-11-23 §8-1 '판 순서': 모든 파트 남은 일 앞 — 미정 → 담당 → 완료(재단만 '안 본 장 먼저'이던 것을 넓힘)
    assert first.keys[2] not in keys and pane["mine_out"] == 1  # 내 작업은 판 밖 '내 공정' 탭(2026-11-28 흐름 — 11-27 '맨 앞'을 대신함)
    assert set(keys[0:2]) == {first.keys[1], second.keys[0]}  # 미정(안 본 장)
    assert set(keys[2:]) == {first.keys[0], second.keys[1]}  # 완료 · 기본은 뒤
    for group in (pane["cards"][0:2], pane["cards"][2:]):  # 묶음 안은 주문 · 장 번호 순
        assert [(c["order_pos"], c["no"]) for c in group] == sorted((c["order_pos"], c["no"]) for c in group)
    edge_cards = _today(_board(edge))["cards"]  # 엣지는 모두 미정 — 주문 · 장 번호 순 그대로
    assert [(c["order_id"], c["no"]) for c in edge_cards] == \
        [(c["order_id"], c["no"]) for c in sorted(edge_cards, key=lambda c: (c["order_pos"], c["no"]))]
    # 순수 함수: 어느 파트든 미정 → 담당 → 완료(손 체크 포함) → 막힘. 검수 전(앞 파트 미완료)도 맨 뒤 한 묶음(UI 평가 D10, 2026-11-29)
    cards = [{"state": "done", "order_pos": 0, "no": 1}, {"state": "none", "order_pos": 0, "no": 2},
             {"state": "need", "order_pos": 0, "no": 3}, {"state": "hand", "order_pos": 0, "no": 4}]
    assert [c["no"] for c in sort_cards(cards, FIRST_WORK)] == [2, 3, 1, 4]
    assert [c["no"] for c in sort_cards(cards, LOOK)] == [2, 3, 1, 4]
    pre = {"state": "none", "order_pos": 0, "no": 5, "block": {"kind": "pre"}}
    assert [c["no"] for c in sort_cards(cards + [pre], LAST_WORK)] == [2, 3, 1, 4, 5]


def test_card_cap_200_reports_hidden_and_counts_everything(app):
    me = _worker("김재단")
    _plain(PART_BOARD_CARD_CAP + 5, name="큰집")
    pane = _today(_board(me))
    assert len(pane["cards"]) == PART_BOARD_CARD_CAP
    assert pane["hidden"] == 5
    assert pane["counts"]["all"] == pane["counts"]["left"] == PART_BOARD_CARD_CAP + 5 and pane["counts"]["unseen"] == PART_BOARD_CARD_CAP + 5
    assert card_counts([]) == {"all": 0, "need": 0, "done": 0, "unseen": 0, "left": 0}


def test_wait_section_reuses_wait_rows_and_no_drawing_production_becomes_an_order_card(app):
    """생산 단계인데 확정 도면 0장 = 기다림 글이 아니라 '도면 없음' 주문 카드 한 장(2026-11-28 흐름 §3-5 · 답 11). 도면·컨펌 기다림은 그대로."""
    me = _worker("김재단")
    bare = _plain(0, name="그림없음")
    _plain(0, name="도면대기", stage="DRAWING")
    _plain(2, name="컨펌대기", stage="CONFIRM")  # 확정 도면이 있어도 단계가 컨펌 — 카드 아님(대조군)
    _plain(1, name="시공대기", stage="CONSTRUCTION")
    made = _plain(2, name="만들집")

    pane = _today(_board(me))
    assert {c["order_id"] for c in pane["cards"]} == {made.id, bare.id}
    assert [(c["key"], c["no"], c["of"], c["order_card"]) for c in pane["cards"] if c["order_id"] == bare.id] == [("@order", 0, 0, True)]
    assert pane["no_drawing_rows"] == []
    assert sorted(r["customer_name"] for r in pane["wait_rows"]) == ["도면대기", "컨펌대기"]
    assert pane["wait_count"] == 2
    assert pane["done_count"] == 1
    assert (pane["orders_total"], pane["drawn_orders"]) == (5, 1)  # "도면 나온 n건" = 진짜 도면이 온 주문만


# --------------------------------------------------------------------------- #
# 쿼리 수 — 표시 줄 읽기 한 번, 카드 수와 무관
# --------------------------------------------------------------------------- #


def test_board_adds_one_query_regardless_of_card_count(app):
    me, park = _worker("김재단"), _worker("박재단")
    order = _plain(4, name="작은집")
    put_mark(order, 0, FIRST_WORK, "NEED", park)
    rows, stats = build_production_home(db_session, me)
    days = production_home_days(rows, get_today_kst(), None)
    small, q_small = _count(lambda: build_part_board(db_session, me, days))
    assert _today(small)["counts"]["all"] == 4

    for i in range(9):  # +36장 → 40장
        big_order = _plain(4, day=i % 3, name=f"큰집{i}")
        put_mark(big_order, 1, FIRST_WORK, "DONE", park)
    rows, stats = build_production_home(db_session, me)
    days = production_home_days(rows, get_today_kst(), None)
    big, q_big = _count(lambda: build_part_board(db_session, me, days))
    assert sum(p["counts"]["all"] for p in big["panes"].values()) == 40
    assert q_small == 1 and 0 <= q_big - q_small <= 1, (q_small, q_big)


def test_replaced_prev_on_identical_updated_at_takes_larger_id_regardless_of_row_order():
    """옛 판 두 장이 같은 시각에 끝났어도(일괄 기본 · 거친 시계) 전 판 이름은 id 큰 줄 — 쿼리 줄 차례와 무관."""
    from types import SimpleNamespace

    at = now_utc_naive()
    row = lambda key, name, rid: SimpleNamespace(order_id=1, drawing_key=key, sheet_id="sh", part=FIRST_WORK, state="DONE",
                                                 done_by_name=name, picked_by_name=None, updated_at=at, id=rid,
                                                 picked_by_user_id=None, done_by_user_id=None, updated_by_user_id=None)
    rows = [row("old-a", "최재단", 9), row("old-b", "박재단", 4)]
    for order in (rows, list(reversed(rows))):
        info = replaced_info(1, {"key": "new", "sheet_id": "sh"}, {"new"}, {(1, "sh"): order}, FIRST_WORK)
        assert info["prev"][FIRST_WORK]["name"] == "최재단"


def test_order_built_on_many_days_shows_its_drawing_card_once(app):
    """시공하는 날마다 한 줄씩 서도(사장님 2026-12-22 "출고 탭과 똑같이 세기") 도면 카드 판에는 도면이 한 번만."""
    dates = ",".join((get_today_kst() + datetime.timedelta(days=n)).isoformat() for n in (-3, -1))
    order = _plain(2, day=-3, name="여러날", extra={"schedule": {"construction": {"date": dates}}})
    boss = user_of(lead(name="반장", part=FIRST_WORK))
    rows, stats = build_production_home(db_session, boss)
    days = production_home_days(rows, get_today_kst(), None, past_hidden=stats["past_hidden"])
    recent = next(pane for pane in days["panes"] if pane["key"] == "recent")
    assert len([r for r in recent["make_rows"] if r["id"] == order.id]) == 2  # 목록 줄은 날마다
    cards = build_part_board(db_session, boss, days, part=FIRST_WORK)["panes"]["recent"]["cards"]
    assert sorted(c["key"] for c in cards) == sorted(order.keys)
