"""도면이 바뀐 뒤 옛 도면 작업 기록 닫기 — 두 경우 모두(사장님 2026-12-02 답 195, 글자 그대로 "두 경우 모두 닫기 (Recommended)").

전에는 옛 도면 작업 기록("옛 도면으로 재단 중(오재단)")이 '내 공정'의 [다시 시작] 카드를 누를 때만 닫혔다. 이제 같은 닫기(같은 함수
``restart_card.closing`` · 같은 이벤트 ``via: 'restart'``)가 두 때 더 된다:

① 날짜 탭 도면 보기에서 새 도면을 [재단 시작] · [재단 같이 작업] — 누른 사람 몫만(다시 시작 카드와 같다).
② 새 도면 그 파트를 다른 사람이 먼저 끝냄(완료 · 기본 · 일괄 기본 — 다시 시작 카드가 안 서서 닫을 길이 없던 몫) — 그 장 그 파트 옛 줄의
   열린 몫 전부. 다른 파트 · 다른 장의 옛 줄은 안 건드린다. 몫의 완료 칸 이름은 그 몫 사람(카드로 닫은 것과 같은 글
   "옛 도면 작업 멈춤(오재단)" — 12-02 답 196, test_production_old_record_stop_word_1202), 이벤트 ``by_name`` 은 끝낸 사람.

되돌리면 실패: 날짜 탭 시작 뒤 옛 줄이 작업 중 · 남이 끝낸 뒤 옛 줄이 작업 중 · 다른 파트 · 다른 장 옛 줄이 닫힘 · 새 도면이 아직 안 끝났는데
닫힘. 이름은 모두 지어낸 값이다(오재단 · 김재단 · 이재단 · 최조립 · 정하늘).
"""
from __future__ import annotations

from tests.domains.test_production_restart_card_1201 import HOME, MINE, _board_card, _ctx, _mine_cards, _press, _send, cohort  # noqa: F401
from tests.support.drawing_fix_transfer_seed import key, login, make_order, quiet, team  # noqa: F401  quiet · team = 준비물
from tests.support.production_part_claim_seed import BULK, events, make_user, row


def _old_events(oid: int, old: str) -> list[dict]:
    return [e.payload for e in events(oid, "PRODUCTION_PART_MARKED") if e.payload.get("key") == old and e.payload.get("via") == "restart"]


def _share(mark) -> list[tuple]:
    return [(m["uid"], m.get("done_uid"), m.get("done_name")) for m in mark.holders]


def _seed(client, team, *, asm: bool = False):
    """정하늘 도면 3장 — 오재단이 도면 2(s1) 재단 작업 중(조립 최조립도 — ``asm``) → 도면팀이 s1 을 고쳐 보냄(새 key ``s1-v2``)."""
    oh = make_user("오재단", part="cut")
    oid = make_order(3, assignees=(team.drawer.id,))
    _press(client, oh, oid, key(oid, "s1"), "take", "none")
    choi = None
    if asm:
        choi = make_user("최조립", part="assemble")
        login(client, choi)
        body = {"order_id": oid, "drawing_key": key(oid, "s1"), "part": "assemble", "action": "take", "seen": "none", "seen_me": "none"}
        assert client.post("/api/production/part-marks", json=body).status_code == 200
    _send(client, team, oid)
    return oh, choi, oid, key(oid, "s1"), key(oid, "s1-v2")


def test_case1_start_from_the_date_board_closes_my_old_share(client, cohort, quiet, team):
    oh, _choi, oid, old, new = _seed(client, team)
    board = _board_card(_ctx(client, oh, HOME + "?tab=parts"), new)
    assert board["replaced"]["label"] == "옛 도면으로 재단 중(오재단)" and not board.get("restart")  # 날짜 탭 도면 보기 — 다시 시작 카드 아님
    _press(client, oh, oid, new, "take", "none")  # 날짜 탭 [재단 시작](몸에 다시 시작 표지 없음)
    closed = row(oid, old, "cut")
    assert closed.state == "DONE" and _share(closed) == [(oh.id, oh.id, "오재단")]  # 옛: NEED — 다시 시작 카드로만 닫혔다
    assert [(p["action"], p["by_name"], p["to"]) for p in _old_events(oid, old)] == [("done", "오재단", "DONE")]
    assert _mine_cards(_ctx(client, oh, MINE))[0]["replaced"]["label"] == "옛 도면 작업 멈춤(오재단)"  # 답 196(옛 "옛 도면으로 재단 완료")


def test_case2_someone_else_finishing_the_new_sheet_closes_the_open_old_shares(client, cohort, quiet, team):
    oh, choi, oid, old, new = _seed(client, team, asm=True)
    lee, kim = make_user("이재단", part="cut"), make_user("김재단", part="cut")
    _press(client, kim, oid, key(oid, "s2"), "take", "none")  # 대조: 바뀌지 않은 장(도면 3) 작업 중
    _press(client, lee, oid, new, "take", "none")
    _press(client, kim, oid, new, "join", "need", seen_by=lee.id)
    _press(client, lee, oid, new, "done", "need", seen_by=lee.id, seen_me="held")
    assert row(oid, old, "cut").state == "NEED" and _old_events(oid, old) == []  # 대조: 새 도면이 아직(김재단 남음) — 안 닫힘
    _press(client, kim, oid, new, "done", "need", seen_by=lee.id, seen_me="held")  # 새 도면 재단 끝
    closed = row(oid, old, "cut")
    assert closed.state == "DONE" and _share(closed) == [(oh.id, oh.id, "오재단")]  # 옛: NEED 그대로("옛 도면으로 재단 중")
    assert [(p["action"], p["by_name"], p["via"]) for p in _old_events(oid, old)] == [("done", "김재단", "restart")]
    assert row(oid, old, "assemble").state == "NEED"  # 대조: 다른 파트(조립) 옛 줄은 그대로
    assert row(oid, key(oid, "s2"), "cut").state == "NEED"  # 대조: 다른 장은 그대로
    page = _ctx(client, oh, MINE)
    assert _mine_cards(page) == [] and page["counts"]["mine"] == 0  # 오재단 '내 공정' — 다시 시작 카드 없음(그대로)


def test_case2_bulk_basic_by_someone_else_closes_too(client, cohort, quiet, team):
    oh, _choi, oid, old, new = _seed(client, team)
    lee = make_user("이재단", part="cut")
    login(client, lee)
    res = client.post(BULK, json={"part": "cut", "seen": "none", "items": [{"order_id": oid, "drawing_key": new}]})
    assert res.status_code == 200 and res.get_json()["data"]["applied"][0]["changed"], res.get_json()
    closed = row(oid, old, "cut")
    assert closed.state == "DONE" and _share(closed) == [(oh.id, oh.id, "오재단")]  # 옛: NEED 그대로
    assert [(p["by_name"], p["via"]) for p in _old_events(oid, old)] == [("이재단", "restart")]
    assert row(oid, new, "cut").state == "BASIC"
