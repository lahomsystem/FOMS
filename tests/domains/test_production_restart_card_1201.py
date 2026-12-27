"""R3 '다시 시작' 카드(사장님 2026-12-01 답 98 · 104, rereview-1129b R3) — 읽기 모델 · 쓰기 API · 수정 제작 뒤.

도면팀이 작업 중이던 장을 고쳐 다시 보내면(새 key) 그 장이 파트 계정 '내 공정'에서 말없이 빠졌다(카드를 지금 확정 도면 key 로만 찾아서).
옛 key 줄(작업 중 · 내 몫 작업 중)은 닫히지 않아 [수정 제작] 뒤 "옛 도면으로 재단 중(오재단)"이 되살아났다.

* 남는다: '내 공정'에 "도면이 바뀌었어요 — 다시 시작" 카드(새 도면 줄이 미정 · 작업 중이고 내가 그 목록에 없을 때) · 위 탭 '내 공정 N' ·
  띠 '전체 N장'도 그 장을 센다. 날짜 판 · 반장 판은 그 전까지 "옛 도면으로 재단 중(오재단)" 그대로(답 104).
* 누르면([재단 시작] · [재단 같이 작업]과 같은 쓰기 — 12-02 답 195 부터 몸 표지 없이 서버가 닫는다) 새 도면이 내 작업이 되고 같은 tx 에서 옛 줄의 **내 몫만** 완료로
  닫힌다(새 열 · 새 JSON 없이 — 사람 목록 완료 칸 · 이벤트 ``via: 'restart'``).
* [수정 제작] 뒤 "옛 도면으로 재단 중"이 되살아나지 않는다.

되돌리면 실패: 장이 '내 공정'에서 빠짐 · 탭 숫자가 그 장을 안 셈 · 누른 뒤 옛 줄이 작업 중 · 남의 옛 몫까지 닫힘 · 수정 제작 뒤 "재단 중" ·
반장 판 · 날짜 판이 바뀜 · 새 도면을 남이 끝냈는데도 카드가 섬. 이름은 모두 지어낸 값이다(오재단 · 김재단 · 박반장 · 김도면 · 고객 정하늘).
"""
from __future__ import annotations

import pytest

from db import db_session
from foms.services.orders import drawing_fix as fx
from foms.services.production.part_board import index_marks, replaced_info
from foms.services.drawing_confirm_cleanup import resolve_final_drawing_files
from foms.services.production.part_constants import PRODUCTION_PART_KEYS
from models import ProductionPartMark
from tests.domains.test_production_flow_read import _capture  # noqa: F401
from tests.support.drawing_fix_transfer_seed import key, make_order, quiet, send, sd_of, team  # noqa: F401  quiet · team = 준비물
from tests.support.production_factory_seed import FLOW_NEW, FLOW_OLD, TABLET, flow_material, set_cookies
from tests.support.production_open_home import HOME
from tests.support.production_part_claim_seed import ONE, events, login, make_user, row
from tests.support.web_page_helpers import tablet_page_html as _html

MINE = HOME + "?tab=mine"
RESTART = "도면이 바뀌었어요 — 다시" + chr(0xA0) + "시작"  # 사장님이 본 글 그대로(답 98 물음 글) — '다시 시작'은 붙인 칸(큰 글자 꺾임)
PARTS = PRODUCTION_PART_KEYS


@pytest.fixture
def cohort(monkeypatch):
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", "all")


def _press(client, who, oid: int, drawing_key: str, action: str, seen: str, **extra):
    login(client, who)
    body = {"order_id": oid, "drawing_key": drawing_key, "part": "cut", "action": action, "seen": seen, "seen_me": "none", **extra}
    resp = client.post(ONE, json=body)
    assert resp.status_code == 200, resp.get_json()
    return resp.get_json()["data"]


def _send(client, team, oid: int) -> None:
    """도면팀이 도면 2(시트 s1)를 고쳐 다시 보냄 — 새 key ``s1-v2``(작업이 닿은 장이라 확인 ack)."""
    login(client, team.drawer)
    res = send(client, "drawing", oid, "s1", ack_worked=["sheet:s1"])
    assert res.status_code == 200, res.get_json()


def _ctx(client, who, url: str) -> dict:
    login(client, who)
    set_cookies(client, TABLET)
    with _capture(client.application) as seen:
        resp = client.get(url)
    assert resp.status_code == 200, resp.status_code
    return seen[0]


def _mine_cards(page: dict) -> list[dict]:
    return [c for d in page["my_steps"]["days"] for o in d["orders"] for c in o["cards"]]


def _board_card(page: dict, drawing_key: str) -> dict:
    return next(c for pane in page["part_board"]["panes"].values() for c in pane["cards"] if c["key"] == drawing_key)


def _seed(client, team):
    """정하늘 도면 3장: 오재단 = 도면 2(s1) 작업 중 → 도면팀이 s1 을 고쳐 보냄, 김재단 = 도면 3(s2) 작업 중(안 바뀐 장 — 대조)."""
    oh, kim = make_user("오재단", part="cut"), make_user("김재단", part="cut")
    oid = make_order(3, assignees=(team.drawer.id,))
    _press(client, oh, oid, key(oid, "s1"), "take", "none")
    _press(client, kim, oid, key(oid, "s2"), "take", "none")
    _send(client, team, oid)
    return oh, kim, oid


# --------------------------------------------------------------------------- #
# 1. '내 공정'에 남는다 — 카드 · 탭 숫자 · 띠 숫자
# --------------------------------------------------------------------------- #
def test_replaced_sheet_stays_in_my_steps_as_restart_card(client, cohort, quiet, team):
    oh, kim, oid = _seed(client, team)
    new = key(oid, "s1-v2")
    page = _ctx(client, oh, MINE)
    cards = _mine_cards(page)
    assert [c["key"] for c in cards] == [new]  # 전에는 [] — 말없이 빠졌다
    card = cards[0]
    assert card["restart"] == RESTART and card["state"] == "none" and not card["mine_row"]
    assert card["replaced"]["label"] == "옛 도면으로 재단 중(오재단)"  # 그 전까지 누가 하던 일인지(답 104)
    assert page["counts"]["mine"] == 1 and page["my_steps"]["strip"][0]["count"] == 1  # 위 탭 '내 공정 1' · 띠 '전체 1장'
    html = _html(client, oh, MINE)
    assert f'data-pp-restart="{RESTART}"' in html
    assert f'data-pp-act="take">{RESTART}</button>' in html and "pp-restart" in html

    kim_page = _ctx(client, kim, MINE)  # 대조: 안 바뀐 장을 작업하는 김재단은 지금 그대로
    kim_cards = _mine_cards(kim_page)
    assert [c["key"] for c in kim_cards] == [key(oid, "s2")] and not kim_cards[0].get("restart") and kim_cards[0]["mine_row"]
    assert kim_page["counts"]["mine"] == 1 and RESTART not in _html(client, kim, MINE)


def test_date_board_and_lead_screens_stay_as_before(client, cohort, quiet, team):
    """대조: 날짜 판(파트 계정) · 반장 판 · 반장 '작업 중'은 그대로 — 새 도면 카드 = 미정 · "옛 도면으로 재단 중(오재단)" · 다시 시작 없음."""
    oh, _kim, oid = _seed(client, team)
    new = key(oid, "s1-v2")
    board = _board_card(_ctx(client, oh, HOME + "?tab=parts"), new)
    assert board["state"] == "none" and board["replaced"]["label"] == "옛 도면으로 재단 중(오재단)" and not board.get("restart")
    lead = make_user("박반장", lead=True)
    lead_page = _ctx(client, lead, HOME + "?tab=parts&part=cut")
    lead_card = _board_card(lead_page, new)
    assert lead_card["replaced"]["label"] == "옛 도면으로 재단 중(오재단)" and not lead_card.get("restart")
    assert (lead_page["counts"]["crew"], lead_page["counts"]["mine"]) == (1, 0)  # 김재단 s2 하나 — 옛 줄은 안 셈(전과 같다)
    lead_html = _html(client, lead, HOME + "?tab=crew")
    assert RESTART not in lead_html and "data-pp-restart" not in lead_html
    assert RESTART not in _html(client, oh, HOME + "?tab=parts")


# --------------------------------------------------------------------------- #
# 2. 누르면 — 새 도면 시작 + 옛 줄 내 몫 닫기(같은 tx)
# --------------------------------------------------------------------------- #
def test_restart_takes_new_sheet_and_closes_only_my_old_share(client, cohort, quiet, team):
    oh, kim = make_user("오재단", part="cut"), make_user("김재단", part="cut")
    oid = make_order(3, assignees=(team.drawer.id,))
    old, new = key(oid, "s1"), key(oid, "s1-v2")
    _press(client, oh, oid, old, "take", "none")
    _press(client, kim, oid, old, "join", "need")  # 둘이 같이 작업하던 장
    _send(client, team, oid)
    assert {c["key"]: c["restart"] for c in _mine_cards(_ctx(client, kim, MINE))} == {new: RESTART}

    data = _press(client, oh, oid, new, "take", "none")
    assert data["changed"] and data["mark"]["state"] == "need"
    fresh = row(oid, new, "cut")
    assert fresh.state == "NEED" and [(m["uid"], bool(m.get("done_at"))) for m in fresh.holders] == [(oh.id, False)]
    closed = row(oid, old, "cut")
    assert closed.state == "NEED"  # 김재단 몫은 아직 — 내 몫만 닫는다
    assert [(m["uid"], m.get("done_uid"), m.get("done_name")) for m in closed.holders] == [(oh.id, oh.id, "오재단"), (kim.id, None, None)]
    mark_events = [e.payload for e in events(oid, "PRODUCTION_PART_MARKED") if e.payload.get("key") == old]
    assert mark_events[-1]["via"] == "restart" and mark_events[-1]["action"] == "done" and mark_events[-1]["by_name"] == "오재단"
    assert (mark_events[-1]["from"], mark_events[-1]["to"]) == ("NEED", "NEED")

    oh_cards = _mine_cards(_ctx(client, oh, MINE))  # 오재단 — 보통 내 작업 카드(다시 시작 아님)
    assert [(c["key"], c.get("restart"), c["mine_row"]) for c in oh_cards] == [(new, None, True)]
    kim_card = _mine_cards(_ctx(client, kim, MINE))[0]  # 김재단 — 새 도면을 오재단이 시작했어도 다시 시작 카드(누르면 같이 작업)
    assert (kim_card["key"], kim_card["restart"], kim_card["state"]) == (new, RESTART, "need")
    assert f'data-pp-act="join">{RESTART}</button>' in _html(client, kim, MINE)

    _press(client, kim, oid, new, "join", "need", seen_by=oh.id)
    closed = row(oid, old, "cut")
    assert closed.state == "DONE" and {m["done_uid"] for m in closed.holders} == {oh.id, kim.id}
    assert [m["uid"] for m in row(oid, new, "cut").holders] == [oh.id, kim.id]
    assert _mine_cards(_ctx(client, kim, MINE))[0]["replaced"]["label"] == "옛 도면 작업 멈춤(오재단 · 김재단)"  # 12-02 답 196(옛 "옛 도면으로 재단 완료")


def test_take_without_my_old_share_is_a_plain_take(client, cohort, quiet, team):
    """대조: 옛 줄이 없는 장 · 남의 옛 줄만 있는 장의 [재단 시작]은 그냥 [재단 시작](다른 줄 · 이벤트 없음 — 남의 옛 몫은 안 닫는다)."""
    oh, kim = make_user("오재단", part="cut"), make_user("김재단", part="cut")
    oid = make_order(3, assignees=(team.drawer.id,))
    _press(client, kim, oid, key(oid, "s1"), "take", "none")
    _send(client, team, oid)
    before = len(events(oid, "PRODUCTION_PART_MARKED"))
    _press(client, oh, oid, key(oid, "s0"), "take", "none")  # 바뀌지 않은 장
    _press(client, oh, oid, key(oid, "s1-v2"), "take", "none")  # 김재단 옛 줄만 있는 장
    assert len(events(oid, "PRODUCTION_PART_MARKED")) == before + 2
    assert row(oid, key(oid, "s1"), "cut").state == "NEED"  # 남의 옛 몫은 그대로
    assert _mine_cards(_ctx(client, kim, MINE))[0]["restart"] == RESTART  # 김재단은 아직 다시 시작 카드(새 도면 = 오재단 작업 중)


def test_no_restart_card_once_someone_finished_the_new_sheet(client, cohort, quiet, team):
    """새 도면을 남이 이미 끝냈으면 다시 시작 카드는 서지 않는다(누를 것이 없다 — 옛 줄은 그 완료 때 닫힌다, 12-02 답 195 ②:
    test_production_old_record_close_1202)."""
    oh, _kim, oid = _seed(client, team)
    new = key(oid, "s1-v2")
    lee = make_user("이재단", part="cut")
    _press(client, lee, oid, new, "take", "none")
    assert _mine_cards(_ctx(client, oh, MINE))[0]["restart"] == RESTART  # 남이 작업 중 — 아직 섬(같이 작업)
    _press(client, lee, oid, new, "done", "need", seen_by=lee.id, seen_me="held")
    page = _ctx(client, oh, MINE)
    assert _mine_cards(page) == [] and page["counts"]["mine"] == 0


# --------------------------------------------------------------------------- #
# 3. [수정 제작] 뒤 옛 글이 되살아나지 않는다
# --------------------------------------------------------------------------- #
def _finish_all_but(oid: int, skip: tuple[str, str], who) -> None:
    """지금 확정 도면 네 파트를 모두 완료로 심는다(``skip`` 자리는 빼고 — 그 자리는 API 로 끝낸다)."""
    for entry in resolve_final_drawing_files(sd_of(oid)):
        for part in PARTS:
            if (entry["key"], part) == skip or row(oid, entry["key"], part) is not None:
                continue
            db_session.add(ProductionPartMark(order_id=oid, drawing_key=entry["key"], sheet_id=entry.get("sheet_id"), part=part,
                                              state="DONE", picked_by_user_id=who.id, picked_by_name=who.name,
                                              done_by_user_id=who.id, done_by_name=who.name))
    db_session.commit()


def _label_after_rework(client, oid: int, new: str) -> str:
    lead = make_user("박반장", lead=True)
    login(client, lead)
    assert client.post(f"/api/orders/{oid}/production/complete", json={}).status_code == 200
    resp = client.post(f"/api/orders/{oid}/production/rework", json={"reason": "문짝 치수", "keys": [new]})
    assert resp.status_code == 200, resp.get_json()
    assert row(oid, new, "cut").state == "NONE"
    sd = sd_of(oid)
    entry = next(e for e in resolve_final_drawing_files(sd) if e["key"] == new)
    db_session.expire_all()
    _slots, by_sheet = index_marks(db_session.query(ProductionPartMark).filter_by(order_id=oid).all())
    info = replaced_info(oid, entry, {e["key"] for e in resolve_final_drawing_files(sd)}, by_sheet, "cut",
                         fx.file_successor(sd).get(new, ""))
    card = _board_card(_ctx(client, lead, HOME + "?tab=parts&part=cut"), new)  # 반장 판 카드 글도 같은 값
    assert card["rework"] and card["replaced"]["label"] == info["label"]
    return info["label"]


def test_rework_does_not_bring_back_the_old_working_label(client, cohort, quiet, team):
    oh, kim, oid = _seed(client, team)
    new = key(oid, "s1-v2")
    _press(client, oh, oid, new, "take", "none")  # '내 공정' 다시 시작
    _press(client, oh, oid, new, "done", "need", seen_by=oh.id, seen_me="held")
    _press(client, kim, oid, key(oid, "s2"), "done", "need", seen_by=kim.id, seen_me="held")
    _finish_all_but(oid, (new, "cut"), make_user("박반장", lead=True))
    label = _label_after_rework(client, oid, new)
    assert "재단 중" not in label and label == "옛 도면 작업 멈춤(오재단)"  # 전에는 "옛 도면으로 재단 중(오재단)"이 되살아났다 · 12-02 답 196 "작업 멈춤"


def test_new_code_makes_the_same_restart_card(client, cohort, quiet, team):
    """새 구역 코드도 도면이 바뀐 내 카드를 다시 시작할 카드로 남긴다."""
    oh, kim, _oid = _seed(client, team)
    for who in (oh, kim):
        old = flow_material(FLOW_OLD, who)
        assert flow_material(FLOW_NEW, who) == old
        cards = [c for d in old["mine"][None]["days"] for o in d["orders"] for c in o["cards"]]
        assert [c.get("restart") for c in cards] == [RESTART if who is oh else None]
