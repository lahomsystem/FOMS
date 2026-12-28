"""생산 도면 카드 빨간 '도면 바뀜' 표 — 실제로 바뀐 장에만(사장님 2026-12-01 답 99 "바뀐 장에만 붙이기", UI 다시 평가 R4).

공장이 도면 2 하나만 [도면 수정 요청] → 도면팀이 [수정 시작] → 그 장만 고쳐 보내도 같은 주문 세 카드(1/3 · 2/3 · 3/3) 모두 빨간
'도면 바뀜'이 붙었다. 까닭 둘: 재전달 줄(``TRANSFER``)과 도면팀 [수정 시작] 줄이 장을 안 실어 '주문 전체'로 읽혔다.

어느 장이 바뀌었는지는 지금 데이터로 안다(새 칸 없음):
* 재전달 줄 = 이번에 보낸 파일(``files``) 가운데 앞 확정 도면(``previous_current_files``)에 없던 key — 같은 시트 새 판은 그 시트 열쇠,
  직접 올린 파일은 그 파일 열쇠(= 지금 카드 열쇠).
* 도면팀 [수정 시작] · [수정 취소] · 공장 요청 반려 줄 = 이벤트에 적힌 장 열쇠(``idents``). 직접 올린 파일이 그 장을 바꿨으면
  ``drawing_fix.file_successor``(새 key → 옛 key) + 전달 이력의 옛 시트 신원으로 지금 카드 열쇠까지 잇는다.

대조군: 모든 장을 새로 보내면 모든 장 · 앞 목록이 없는 옛 재전달 줄 · 장 열쇠가 없는 옛 도면팀 줄 · 시공일은 지금처럼 모든 장.
답 66 의 '도면 수정 중'(영업 요청) · '공장 바뀜' 표는 그대로(test_production_marks_words_1129).

진짜 API(도면팀 [수정 시작] · 수정본 전달)로 만든 주문을 생산 판 읽기 모델로 본다. 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import datetime

from db import db_session
from foms.areas.production_base.service import change_tag as new_ct
from foms.services.datetime_kst import get_today_kst, now_utc_naive
from foms.services.production import change_tag as ct
from foms.services.production.change_tag import change_tag
from foms.services.production_change_alerts import _build_change_lists, _drawing_fix_item
from models import Order, OrderEvent
from tests.domains.test_production_part_board import _board, _today
from tests.domains.test_production_part_board import _user as _board_user
from tests.support import production_words_factory as factory_words, production_words_work as work_words
from tests.support.drawing_fix_transfer_seed import (  # noqa: F401  quiet · team = 시험 준비물
    key,
    login,
    make_order,
    manual_key,
    patch,
    quiet,
    sd_of,
    send,
    team,
)

CHANGED = factory_words.DRAWING_CHANGED
REVISING = work_words.REVISING_TAG  # 새 도면이 오기 전 [수정 시작]만 온 장(사장님 2026-12-02 답 194)


def _on_board(oid: int) -> None:
    """수정본 주문을 날짜 판(내일 장)에 세운다 — 시공일 내일 · 품목 · 만든 때는 한 시간 전(창 시작이 쓰기보다 앞)."""
    when = (get_today_kst() + datetime.timedelta(days=1)).isoformat()
    patch(oid, schedule={"construction": {"date": when}}, items=[{"product_name": "붙박이장", "spec_width": "2400"}])
    order = db_session.get(Order, oid)
    order.erp_construction_date = when
    order.created_at = now_utc_naive() - datetime.timedelta(hours=1)
    order.erp_stage_updated_at = None
    # 준비하며 시공일을 처음 넣은 줄(시공일 동기화가 남김)은 지운다 — 이 시험은 도면 줄만 본다(시공일은 모든 장 — 아래 대조군)
    db_session.query(OrderEvent).filter_by(order_id=oid, event_type="CONSTRUCTION_DATE_CHANGED").delete()
    db_session.commit()


def _tags(oid: int, part: str = "edge") -> dict[int, tuple[bool, str]]:
    db_session.expire_all()
    pane = _today(_board(_board_user("한관리자", role="ADMIN"), part, keep_mine=True))
    return {c["no"]: (c["has_changes"], c["chg_text"]) for c in pane["cards"] if c["order_id"] == oid}


def test_fix_start_then_uploaded_file_marks_only_the_changed_sheet(client, quiet, team):
    oid = make_order(3, assignees=(team.drawer.id,))
    _on_board(oid)
    login(client, team.drawer)
    started = client.post(f"/api/orders/{oid}/drawing/fix/start", json={"targets": [{"key": key(oid, "s1")}]})
    assert started.status_code == 200, started.get_json()
    upload = {"key": manual_key(oid, "new"), "filename": "new.pdf", "replace_of": key(oid, "s1")}
    sent = send(client, "drawing", oid, manual=[upload])
    assert sent.status_code == 200, sent.get_json()
    sd = sd_of(oid)
    assert [f["key"].rsplit("/", 1)[-1] for f in sd["drawing_current_files"]] == ["s0.png", "new.pdf", "s2.png"]
    # 옛: 세 장 모두 (True, '도면 바뀜') — 재전달 줄 · [수정 시작] 줄이 장을 몰라 주문 전체였다
    assert _tags(oid) == {1: (False, ""), 2: (True, CHANGED), 3: (False, "")}
    assert _tags(oid, "cut") == {1: (False, ""), 2: (True, CHANGED), 3: (False, "")}  # 어느 파트 판이든 같다


def test_wizard_sheet_resend_marks_only_that_sheet(client, quiet, team):
    oid = make_order(3, assignees=(team.drawer.id,))
    _on_board(oid)
    login(client, team.drawer)
    assert send(client, "drawing", oid, "s1").status_code == 200  # 마법사 시트 s1 새 판(같은 시트 신원)
    assert _tags(oid) == {1: (False, ""), 2: (True, CHANGED), 3: (False, "")}  # 옛: 세 장 모두


def test_control_resending_every_sheet_marks_every_sheet(client, quiet, team):
    oid = make_order(3, assignees=(team.drawer.id,))
    _on_board(oid)
    login(client, team.drawer)
    assert send(client, "drawing", oid, "s0", "s1", "s2").status_code == 200
    assert _tags(oid) == {1: (True, CHANGED), 2: (True, CHANGED), 3: (True, CHANGED)}  # 모두 바뀜 = 모두 표


def test_control_lines_that_do_not_know_the_sheet_still_mark_every_sheet():
    entries = [{"key": "k0", "sheet_id": "s0"}, {"key": "k1", "sheet_id": "s1"}, {"key": "k2"}]
    at = (now_utc_naive().replace(microsecond=0) + datetime.timedelta(hours=1)).strftime("%Y-%m-%d %H:%M:%S")
    old_line = {"action": "TRANSFER", "transferred_at": at, "hotfix": True, "files": [{"key": "k1", "sheet_id": "s1"}]}  # 앞 목록 없음
    alerts, _ = _build_change_lists([], {"drawing_current_files": entries, "drawing_transfer_history": [old_line]}, None, None)
    assert "targets" not in alerts[0]
    assert all(change_tag(ct.card_alerts(alerts, e, entries)) == CHANGED for e in entries)
    event = OrderEvent(order_id=1, event_type="DRAWING_FIX_STARTED", payload={"numbers": [2], "by_name": "김도면"})  # 열쇠 없는 옛 줄
    item = _drawing_fix_item(event)
    assert item is not None and "targets" not in item
    # [수정 시작] 줄만 온 장 = "도면 수정 중"(사장님 2026-12-02 답 194 — 전에는 '도면 바뀜'), 열쇠 없는 옛 줄이라 모든 장
    assert all(change_tag(ct.card_alerts([item], e, entries)) == REVISING for e in entries)
    date = {"kind": "construction_date", "label": "시공일 변경"}
    assert all(change_tag(ct.card_alerts([date], e, entries)) == factory_words.INSTALL_DAY_CHANGED for e in entries)  # 시공일 = 주문 전체


def test_targets_from_sent_files_and_successor_chain():
    before = [{"key": "a0", "sheet_id": "s0"}, {"key": "a1", "sheet_id": "s1"}, {"key": "a2"}]
    line = {"action": "TRANSFER", "previous_current_files": before,
            "files": [{"key": "a0", "sheet_id": "s0"}, {"key": "b1", "sheet_id": "s1"}, {"key": "up.pdf"}]}
    assert ct.transfer_targets(line) == ["sheet:s1", "file:up.pdf"]  # 그대로 보낸 a0 은 안 바뀜
    assert ct.transfer_targets({"action": "TRANSFER", "files": line["files"]}) == []  # 앞 목록 없는 옛 줄 = 모름
    # 직접 올린 파일 up.pdf 가 시트 s1(옛 key a1)을 바꾸고, 다시 up2.pdf 가 up.pdf 를 바꿈 — 옛 열쇠에서 지금 열쇠까지 잇는다
    sd = {"drawing_transfer_history": [{"action": "TRANSFER", "previous_current_files": before, "files": [{"key": "up.pdf"}]}],
          "drawing_current_files": [{"key": "a0", "sheet_id": "s0"}, {"key": "up2.pdf"}, {"key": "a2"}],
          "drawing_fix": {"file_successor": {"up.pdf": "a1", "up2.pdf": "up.pdf"}}}
    moved = ct.successor_idents(sd)
    assert moved == {"sheet:s1": "file:up.pdf", "file:a1": "file:up.pdf", "file:up.pdf": "file:up2.pdf"}
    assert ct.follow_idents(["sheet:s1"], moved) == ["sheet:s1", "file:up.pdf", "file:up2.pdf"]
    assert ct.successor_idents({"drawing_current_files": before}) == {}  # 짝 없음
    event = OrderEvent(order_id=1, event_type="DRAWING_FIX_STARTED", payload={"numbers": [2], "idents": ["sheet:s1"], "by_name": "김도면"})
    item = _drawing_fix_item(event, moved)
    entries = sd["drawing_current_files"]
    assert [change_tag(ct.card_alerts([item], e, entries)) for e in entries] == ["", REVISING, ""]  # 이어받은 장에만(글 = 답 194)


def test_new_code_follows_replaced_files_the_same():
    """직접 올려 바꾼 도면을 새 코드가 옛 코드와 똑같이 잇는다. 이력이 비었거나 꼴이 어긋난 주문도 같다."""
    a, b, c = {"key": "a", "sheet_id": "s1"}, {"key": "b", "sheet_id": "s1"}, {"key": "c"}
    histories = [None, "글", [], [{"previous_current_files": [a], "files": [c]}], ["글", {"files": [b, {"key": ""}, "글"]}],
                 [{"files": [a]}, {"files": [{"key": "a", "sheet_id": "s9"}]}]]
    currents = [None, [], [c], [{"key": "a", "sheet_id": "s7"}, c]]
    tables = [None, {"file_successor": {}}, {"file_successor": {"c": "a"}}, {"file_successor": {"c": "b", "b": "a"}},
              {"file_successor": {"c": "c"}}]
    moved = []
    for history in histories:
        for current in currents:
            for table in tables:
                sd = {"drawing_transfer_history": history, "drawing_current_files": current, "drawing_fix": table}
                moved.append(ct.successor_idents(sd))
                assert new_ct.successor_idents(sd) == moved[-1], sd
    assert new_ct.successor_idents(None) == ct.successor_idents(None) == {}
    assert {"sheet:s1": "file:c", "file:a": "file:c"} in moved
