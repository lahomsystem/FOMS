"""원래 도면으로 돌아간 장은 빨간 표 빼기(사장님 2026-12-02 답 207 ①, 글자 그대로 "취소 · 반려한 장은 표 빼기").

선택지 설명: "새 도면이 오지 않고 원래 도면으로 돌아간 장이라 빨간 표를 붙이지 않습니다('바뀐 것' 탭 줄은 그대로 남음)."

도면팀이 [수정 시작] 뒤 [수정 취소]만 누른 장 · 공장 요청을 반려한 장은 새 도면이 안 왔는데 카드에 빨간 "도면 바뀜"이 붙었다.
이제 그 줄(그리고 [수정 취소]가 취소한 그 앞 [수정 시작] 줄)은 카드 표를 짓지 않는다. 그 장에 다른 바뀐 것(재전달 · 시공일)이
같이 있으면 그 표는 그대로, 다시 [수정 시작]을 누르면 "도면 수정 중", 영업 수정 요청이 아직 열려 있으면 "도면 수정 중" 그대로.
'바뀐 것' 탭 줄("도면 수정 취소" · "도면 수정 요청 반려")은 그대로 남는다.

진짜 API(도면팀 [수정 시작] · [수정 취소] · [요청 반려])로 만든 주문을 생산 판 읽기 모델로 본다. 되돌리면 실패: 취소 · 반려한 장에
"도면 바뀜" · '바뀐 것' 줄이 사라짐 · 대조군 표가 바뀜. 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

from db import db_session
from foms.services.orders.drawing_fix_marks import FIX_STARTED_EVENT, FIX_STOPPED_EVENT
from foms.services.orders.drawing_fix_requests import REJECT_EVENT
from foms.services.production import change_tag as ct
from foms.services.production.change_tag import change_tag
from foms.services.production_change_alerts import DRAWING_FIX_LINE_LABELS, collect_production_change_alerts
from models import Order
from tests.domains.test_production_changed_sheet_tag_1201 import _on_board, _tags
from tests.support import production_words_factory as factory_words, production_words_work as work_words
from tests.support.drawing_fix_transfer_seed import key, login, make_order, patch, quiet, send, team  # noqa: F401  quiet · team = 준비물
from tests.support.graft_char import fresh_tick

REVISING, CHANGED, NONE = work_words.REVISING_TAG, factory_words.DRAWING_CHANGED, (False, "")


def _fix(client, oid: int, how: str) -> None:
    fresh_tick()  # 앞 줄과 시각이 같으면 어느 것이 마지막인지 가릴 수 없다
    res = client.post(f"/api/orders/{oid}/drawing/fix/{how}", json={"targets": [{"key": key(oid, "s1")}]})
    assert res.status_code == 200, res.get_json()


def _labels(oid: int) -> list[str]:
    db_session.expire_all()
    order = db_session.get(Order, oid)
    return [a["label"] for a in collect_production_change_alerts(db_session, [order], None)[oid]["alerts"]]


def test_fix_started_then_stopped_sheet_has_no_tag(client, quiet, team):
    oid = make_order(3, assignees=(team.drawer.id,))
    _on_board(oid)
    login(client, team.drawer)
    _fix(client, oid, "start")
    assert _tags(oid, "cut") == {1: NONE, 2: (True, REVISING), 3: NONE}
    _fix(client, oid, "stop")
    assert _tags(oid, "cut") == {1: NONE, 2: NONE, 3: NONE}  # 옛: 2: (True, '도면 바뀜') — 새 도면이 안 왔는데
    assert _tags(oid, "edge") == {1: NONE, 2: NONE, 3: NONE}  # 어느 파트 판이든 같다
    assert sorted(_labels(oid)) == ["도면 수정 중", "도면 수정 취소"]  # '바뀐 것' 탭 줄은 그대로
    _fix(client, oid, "start")  # 다시 [수정 시작] = 다시 "도면 수정 중"
    assert _tags(oid, "cut") == {1: NONE, 2: (True, REVISING), 3: NONE}
    _fix(client, oid, "stop")
    assert send(client, "drawing", oid, "s1").status_code == 200  # 대조군: 그 뒤 새 도면이 오면 "도면 바뀜"
    assert _tags(oid, "cut") == {1: NONE, 2: (True, CHANGED), 3: NONE}


def test_rejected_factory_request_sheet_has_no_tag(client, quiet, team, monkeypatch):
    monkeypatch.setattr("foms.api.drawing.erp_orders_drawing_fix.enqueue_push_for_notification", lambda *a, **k: None)
    monkeypatch.setattr("foms.api.drawing.erp_orders_drawing_fix.emit_erp_notification_to_users", lambda *a, **k: None)
    oid = make_order(3, assignees=(team.drawer.id,))
    request = {"id": "fr_a1", "from": "factory", "targets": ["sheet:s1"], "numbers": [2], "note": "측판 길이가 달라요", "photos": [],
               "factory": 1, "by_user_id": team.admin.id, "by_name": "박반장", "at": "2026-11-25T04:40:00Z", "state": "open",
               "checked": False, "checked_by_name": None, "checked_at": None, "resolved": [], "done_at": None,
               "rejected_by_user_id": None, "rejected_by_name": None, "rejected_at": None, "reject_note": None}
    patch(oid, drawing_fix={"requests": [request], "log": []})
    _on_board(oid)
    login(client, team.drawer)
    res = client.post(f"/api/orders/{oid}/drawing/fix/requests/fr_a1/reject", json={"note": "실측과 같아요"})
    assert res.status_code == 200, res.get_json()
    assert _tags(oid, "cut") == {1: NONE, 2: NONE, 3: NONE}  # 옛: 2: (True, '도면 바뀜')
    assert _labels(oid) == ["도면 수정 요청 반려"]  # '바뀐 것' 탭 줄은 그대로


def test_tag_rule_with_other_changes():
    """카드 한 장의 줄(가장 새 줄이 앞 — home_alerts 차례)로 본 규칙."""
    start = {"kind": "drawing", "label": DRAWING_FIX_LINE_LABELS[FIX_STARTED_EVENT]}
    stop = {"kind": "drawing", "label": DRAWING_FIX_LINE_LABELS[FIX_STOPPED_EVENT]}
    reject = {"kind": "drawing", "label": DRAWING_FIX_LINE_LABELS[REJECT_EVENT]}
    request = {"kind": "drawing", "label": ct.REVISION_REQUEST_LABEL}
    resend = {"kind": "drawing", "label": "도면 재전달"}
    date = {"kind": "construction_date", "label": "시공일 변경"}
    assert (ct.FIX_STOPPED_LABEL, ct.FIX_REJECTED_LABEL) == (stop["label"], reject["label"])  # '바뀐 것' 줄 글과 같은 값
    assert change_tag([stop, start]) == change_tag([stop]) == change_tag([reject]) == ""  # 옛: "도면 바뀜"
    assert change_tag([start, stop, start]) == REVISING  # 취소 뒤 다시 시작
    assert change_tag([reject, start]) == REVISING  # 반려해도 도면팀이 고치는 중이면 그대로
    assert change_tag([stop, start, request]) == REVISING  # 영업 수정 요청은 아직 열려 있다
    assert change_tag([date, stop, start]) == change_tag([stop, start, date]) == factory_words.INSTALL_DAY_CHANGED  # 다른 바뀐 것은 그대로
    assert change_tag([resend, stop, start]) == change_tag([stop, start, resend]) == CHANGED
