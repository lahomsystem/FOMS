"""검수 직원 [제작 완료] 뒤 결과 글(11-29 다시 훑기 R1 — 사장님 "검수 직원에게도 뜨게").

작업 시트 단추를 누르면 ``tablet-domain-sheets.js`` 가 ``window.FomsSheetRework.done`` 으로 결과 글("제작 완료했어요")을 맡기고,
다시 받은 화면에서 ``foms-production-sheet-rework.js`` 가 상태 줄에 한 번 보인다. 그런데 이 스크립트가 반장 · 관리자
(``order.can_revert``) 화면에만 실려서, 검수 파트 계정은 [제작 완료]를 눌러도 맡길 곳도 보일 곳도 없어 글이 안 떴다.
이제 [제작 완료]를 누를 수 있는 사람(``can_revert`` 또는 ``can_finish``)이면 누르기 전 화면 · 다시 받은 화면 둘 다에 실린다.
글이 맡겨지고 보이는 동작 자체는 ``test_production_flow_polish_1129.test_sheet_buttons_leave_one_line_after_reload`` 가 본다.

되돌리면 실패: 검수 직원 화면(제작 중 · 제작 완료)에 스크립트가 없음.
대조군: 검수 직원에게 반장 전용 단추([보류] · [제작 시작 취소] · [완료 취소] · [수정 제작] · 고르기 창)가 생김 ·
[제작 완료]가 없는 사람(재단 파트 계정 · 파트도 반장도 아닌 생산팀)에게 스크립트가 실림 · 반장 화면에서 빠짐. 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

from foms.services.production.part_constants import PRODUCTION_PART_KEYS
from tests.support.asset_urls import hashed_asset_ref
from tests.support.production_factory_seed import TABLET, factory_user, set_cookies
from tests.support.production_home_step_panel_seed import add_order, get_html
from tests.support.production_open_sheet import SHEET
from tests.support.production_part_claim_seed import login

PARTS = PRODUCTION_PART_KEYS
NOTICE_JS = hashed_asset_ref("js/production/foms-production-sheet-rework.js")
COMPLETE = 'data-tablet-sheet-action="production-complete"'
#: 반장 · 관리자 전용(``order.can_revert``) — 검수 직원 화면에 하나라도 생기면 안 된다
LEAD_ONLY = ('data-tablet-sheet-action="production-hold"', 'data-tablet-sheet-action="production-cancel"',
             'data-tablet-sheet-action="production-start"', 'data-tablet-sheet-action="production-uncomplete"',
             'data-tablet-sheet-action="production-rework"', "data-foms-rework-pick", "data-foms-sheet-reopen")


def _sheet(client, oid: int) -> str:
    set_cookies(client, TABLET)
    return get_html(client, f"{SHEET}/{oid}")


def _lead_only(page: str) -> list[str]:
    return [mark for mark in LEAD_ONLY if mark in page]


def test_검수_직원도_제작_완료_결과_글_스크립트가_실린다(client) -> None:
    han = factory_user("한검수", part="inspect")
    oid = add_order("정하늘", 2, done=PARTS, pngs=0).id
    login(client, han)
    before = _sheet(client, oid)  # 누르는 화면 — 결과 글을 맡기는 쪽(done)
    assert COMPLETE in before and "data-foms-sheet-status" in before
    assert NOTICE_JS in before
    assert _lead_only(before) == []

    reply = client.post(f"/api/orders/{oid}/production/complete", json={})
    assert reply.status_code == 200 and reply.get_json()["success"] is True, reply.get_json()
    after = _sheet(client, oid)  # 다시 받은 화면(제작 완료) — 결과 글을 보이는 쪽(showNotice)
    assert "data-foms-sheet-status" in after and NOTICE_JS in after
    assert _lead_only(after) == []  # 완료 취소 · 수정 제작은 여전히 반장 · 관리자만


def test_반장은_그대로이고_제작_완료가_없는_사람에게는_안_실린다(client) -> None:
    oid = add_order("윤봄", 2, done=PARTS, pngs=0).id
    login(client, factory_user("박반장", lead=True))
    lead = _sheet(client, oid)
    assert COMPLETE in lead and NOTICE_JS in lead

    for who in (factory_user("김재단", part="cut"), factory_user("이생산")):  # 쓰기 단추 줄은 있지만 [제작 완료]는 없다
        login(client, who)
        page = _sheet(client, oid)
        assert "data-foms-sheet-status" in page, who.name
        assert COMPLETE not in page and "foms-production-sheet-rework.js" not in page, who.name
