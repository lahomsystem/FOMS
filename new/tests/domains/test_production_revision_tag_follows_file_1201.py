"""영업 수정 요청의 '도면 수정 중' 표 — 요청한 장에만(사장님 2026-12-01 답 124 "요청한 장에만").

지금 동작을 잰 것(관리자 계정으로 같은 요청 줄 · 도면팀 [수정 시작] · 반영 완료 체크 · 그 장 재전달 — 진짜 API):
① 요청 직후 = 도면 2 에만 '도면 수정 중'(답 66 이 이미 고침) ② [수정 시작] 뒤 = 도면 2 에만 '도면 수정 중'(12-02 답 194 — 전에는 도면팀 줄이
섞여 '도면 바뀜') ③ 마법사 시트 새 판으로
다시 보내면 = 도면 2 에만 '도면 바뀜'. 어긋난 때는 하나 — ③ 그 장을 **직접 올린 파일로 바꿔** 보내면 요청 줄의 장 열쇠(sheet:s1)가 지금 장
어느 것에도 안 맞아 '주문 전체'로 읽혀 도면 1 · 3 에도 '도면 수정 중'이 붙었다. 이제 요청 줄도 파일 이어받기(``drawing_fix.file_successor``)를
따라 새 파일 카드에만 붙는다. 대조군: 대상을 안 고른 요청은 지금처럼 모든 장 · 시트 새 판 길은 그대로.

이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import pytest

from foms.services.production import change_tag as ct
from foms.services.production.change_tag import REVISION_TAG, change_tag
from foms.services.production_change_alerts import _build_change_lists
from tests.domains.test_production_changed_sheet_tag_1201 import CHANGED, _on_board, _tags
from tests.support.drawing_fix_transfer_seed import key, login, make_order, manual_key, quiet, sd_of, send, team  # noqa: F401

NONE = (False, "")


def _request_fix_and_check(client, team, oid: int) -> None:
    """도면 2(s1) 수정 요청 → 도면팀 [수정 시작] → 요청 '반영 완료' 체크(재전달 문)."""
    login(client, team.admin)
    res = client.post(f"/api/orders/{oid}/request-revision", json={"note": "측판 길이", "target_drawing_keys": [key(oid, "s1")]})
    assert res.status_code == 200, res.get_json()
    login(client, team.drawer)
    assert client.post(f"/api/orders/{oid}/drawing/fix/start", json={"targets": [{"key": key(oid, "s1")}]}).status_code == 200
    line = next(h for h in reversed(sd_of(oid)["drawing_transfer_history"]) if h.get("action") == "REQUEST_REVISION")
    check = client.post(f"/api/orders/{oid}/request-revision-check",
                        json={"request_at": line["at"], "by_user_id": line["by_user_id"], "checked": True})
    assert check.status_code == 200, check.get_json()


def test_request_tag_stays_on_the_requested_sheet_until_resend(client, quiet, team):
    oid = make_order(3, assignees=(team.drawer.id,))
    _on_board(oid)
    login(client, team.admin)
    assert client.post(f"/api/orders/{oid}/request-revision",
                       json={"note": "측판 길이", "target_drawing_keys": [key(oid, "s1")]}).status_code == 200
    assert _tags(oid, "cut") == {1: NONE, 2: (True, REVISION_TAG), 3: NONE}  # ① 이미 그 장에만(답 66)


@pytest.mark.parametrize("how", ["sheet", "file"])
def test_after_resend_request_tag_is_not_spread_to_other_sheets(client, quiet, team, how):
    oid = make_order(3, assignees=(team.drawer.id,))
    _on_board(oid)
    _request_fix_and_check(client, team, oid)
    assert _tags(oid, "cut") == {1: NONE, 2: (True, REVISION_TAG), 3: NONE}  # ② [수정 시작] 뒤 — 그 장에만, 새 도면 전이라 '도면 수정 중'(답 194)
    if how == "sheet":
        sent = send(client, "drawing", oid, "s1")
    else:  # 그 장을 직접 올린 파일로 바꿔 보냄(장 열쇠 sheet:s1 → file:…new.pdf)
        sent = send(client, "drawing", oid, manual=[{"key": manual_key(oid, "new"), "filename": "new.pdf", "replace_of": key(oid, "s1")}])
    assert sent.status_code == 200, sent.get_json()
    # ③ 옛(file): {1: (True, '도면 수정 중'), 2: (True, '도면 바뀜'), 3: (True, '도면 수정 중')} — 요청 줄이 주문 전체로 퍼졌다
    assert _tags(oid, "cut") == {1: NONE, 2: (True, CHANGED), 3: NONE}
    assert _tags(oid, "edge") == {1: NONE, 2: (True, CHANGED), 3: NONE}  # 어느 파트 판이든 같다


def test_request_targets_follow_the_file_that_replaced_the_sheet():
    before = [{"key": "a0", "sheet_id": "s0"}, {"key": "a1", "sheet_id": "s1"}, {"key": "a2", "sheet_id": "s2"}]
    now = [{"key": "a0", "sheet_id": "s0"}, {"key": "up.pdf"}, {"key": "a2", "sheet_id": "s2"}]
    sd = {"drawing_current_files": now, "drawing_fix": {"file_successor": {"up.pdf": "a1"}},
          "drawing_transfer_history": [{"action": "TRANSFER", "previous_current_files": before, "files": [{"key": "up.pdf"}]}]}
    line = {"action": "REQUEST_REVISION", "target_idents": ["sheet:s1"], "target_drawing_keys": ["a1"]}
    moved = ct.successor_idents(sd)
    assert ct.revision_targets(line, sd) == ["sheet:s1"]  # 이어받기 없이 부르면 지금 그대로
    assert ct.revision_targets(line, sd, moved) == ["sheet:s1", "file:up.pdf"]
    request = {"kind": "drawing", "label": "도면 수정 요청", "targets": ct.revision_targets(line, sd, moved)}
    assert [change_tag(ct.card_alerts([request], e, now)) for e in now] == ["", REVISION_TAG, ""]


def test_control_requests_without_a_target_still_mark_every_sheet():
    """대조: 대상을 안 고른 요청(옛 줄 · 한 장짜리 주문 밖) · 장을 못 푸는 옛 줄은 지금처럼 모든 장."""
    entries = [{"key": "k0", "sheet_id": "s0"}, {"key": "k1", "sheet_id": "s1"}, {"key": "k2"}]
    sd = {"drawing_current_files": entries, "drawing_fix": {"file_successor": {"k2": "gone"}},
          "drawing_transfer_history": [{"action": "REQUEST_REVISION", "at": "2999-01-01 00:00:00"}]}
    alerts, _ = _build_change_lists([], sd, None, None)
    assert alerts[0]["targets"] == []
    assert all(change_tag(ct.card_alerts(alerts, e, entries)) == REVISION_TAG for e in entries)
