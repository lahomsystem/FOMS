"""보류 중 [제작 완료] — 보류를 못 푸는 사람은 물음 창 대신 안내 글만(사장님 2026-11-29 "창 대신 안내 글만").

검수 직원이 작업 시트를 열어 둔 사이 반장이 보류를 걸면 [제작 완료] 응답이 409 ``HOLD_ACTIVE`` 다. 예전엔 "보류를 해제하고 진행할까요?"
창이 떴고, 눌러도 서버가 403 ``LEAD_REQUIRED`` 로 거절했다(``complete_order._complete_gates`` — 판정 ``can_revert_completed``).
이제 보류를 못 푸는 사람(서버 ``order.can_revert`` 아님 — 검수 파트 계정)의 [제작 완료]에는 ``data-foms-sheet-no-release`` 가 실리고,
JS 는 창 없이 시트 상태 줄에 "보류 중인 주문이에요. 반장에게 풀어 달라고 해 주세요." 한 줄만 쓴다 — 다시 보내지 않는다(12-02 답 193 —
카드 말풍선 직원 글과 같은 글).
반장 · 관리자는 지금처럼 묻고 ``release_hold`` 로 한 번 더 보낸다.

되돌리면 실패: 검수 계정 [제작 완료]에 표시가 없음 · 반장 · 관리자 단추에 표시가 생김 · 검수 계정에 물음 창이 뜸 · release_hold 를 다시 보냄 ·
안내 글이 다름. 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import re

from db import db_session
from models import Order
from tests.domains.test_production_finish_path_1129 import PARTS, _hold
from tests.domains.test_production_sheet_app_confirm_1127 import PARTS_JS, SHEETS_JS, _act, _run, _sheet
from tests.support.production_factory_seed import factory_user
from tests.support.production_home_step_panel_seed import add_order
from tests.support.production_part_claim_seed import login

NO_RELEASE = "data-foms-sheet-no-release"
TELL = "보류 중인 주문이에요. 반장에게 풀어 달라고 해 주세요."


def _complete_tag(page: str) -> str:
    found = re.search(r'<button [^>]*data-tablet-sheet-action="production-complete"[^>]*>', page)
    assert found, "작업 시트에 [제작 완료]가 있다"
    return found.group(0)


def test_검수_직원은_보류_물음_창_없이_안내_글만_Node(client, tmp_path) -> None:
    han = factory_user("한검수", part="inspect")
    oid = add_order("정하늘", 2, done=PARTS, pngs=0).id
    login(client, han)
    page = _sheet(client, oid)  # 연 때는 보류 아님 — [제작 완료]가 보인다
    assert NO_RELEASE in _complete_tag(page)
    _hold(oid)  # 그 사이 반장이 보류
    reply = client.post(f"/api/orders/{oid}/production/complete", json={})
    assert reply.status_code == 409 and reply.get_json()["code"] == "HOLD_ACTIVE", reply.get_json()
    _run(tmp_path, page, {"scripts": [PARTS_JS, SHEETS_JS], "cohort": False, "app": [
        {"sel": _act("production-complete", oid), "title": "제작을 완료할까요?", "body": "", "yes": "제작 완료",
         "url": f"/api/orders/{oid}/production/complete", "post": {}, "tell": TELL, "reply": reply.get_json()},
    ]})
    db_session.expire_all()
    order = db_session.get(Order, oid)
    assert order.erp_stage_code in ("생산", "PRODUCTION") and order.structured_data["production"]["hold"]["active"] is True  # 주문 그대로


def test_반장과_관리자는_지금처럼_묻고_풀고_진행한다_Node(client, tmp_path) -> None:
    oid = add_order("윤봄", 2, done=PARTS, pngs=0).id
    for who in (factory_user("박반장", lead=True), factory_user("정관리", role="ADMIN", team="CS")):  # 대조군 — 표시 0 · 물음 창 → release_hold
        login(client, who)
        page = _sheet(client, oid)
        assert NO_RELEASE not in _complete_tag(page), who.name
        _run(tmp_path, page, {"scripts": [PARTS_JS, SHEETS_JS], "cohort": False, "app": [
            {"sel": _act("production-complete", oid), "title": "제작을 완료할까요?", "body": "", "yes": "제작 완료",
             "url": f"/api/orders/{oid}/production/complete", "post": {}, "hold": "자재 기다림"},
        ]})
