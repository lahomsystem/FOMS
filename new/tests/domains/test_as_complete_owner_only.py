"""AS 완료는 그 건 담당 기사와 사무실만 — 사장님 2026-12-23 "담당 기사와 사무실만"(2026-12-16 '시공팀 누구나'를 바꿈).

두 길(폰 [AS 처리 완료] · 완료일 칸)과 폰 화면을 함께 본다. 이름 · 주소는 지어낸 것.
"""
from __future__ import annotations

import pytest

from foms.services.orders.as_cycle_service import cycle_status
from tests.domains import test_as_done_phone_screen as phone
from tests.domains.test_as_cancel import _login
from tests.domains.test_as_installer_done_api import _assign, _cycle, _done, _open_as, _snapshot, _today


def _done_by_date_field(client, oid: int):
    return client.post("/api/update_order_field", json={
        "order_id": oid, "field": "as_completed_date", "value": _today()})


WAYS = pytest.mark.parametrize("finish", [_done, _done_by_date_field], ids=["phone", "date-field"])


@WAYS
def test_other_installer_is_told_whose_case_it_is(client, finish) -> None:
    oid = _open_as(client)
    _assign(oid, "가짜담당", "가짜보조")
    _login(client, role="STAFF", team="CONSTRUCTION")
    before = _snapshot(oid)
    resp = finish(client, oid)
    body = resp.get_json()
    assert resp.status_code == 403 and body["success"] is False
    assert body["message"].startswith("가짜담당, 가짜보조 기사님 담당이라")
    assert _snapshot(oid) == before


@WAYS
def test_no_installer_yet_blocks_crew(client, finish) -> None:
    oid = _open_as(client)
    _login(client, role="STAFF", team="CONSTRUCTION")
    before = _snapshot(oid)
    resp = finish(client, oid)
    assert resp.status_code == 403 and "아직 정해지지 않아" in resp.get_json()["message"]
    assert _snapshot(oid) == before


@WAYS
def test_one_of_the_assigned_installers_can_finish(client, finish) -> None:
    oid = _open_as(client)
    me = _login(client, role="STAFF", team="CONSTRUCTION").name
    _assign(oid, "가짜담당", me)
    resp = finish(client, oid)
    assert resp.status_code == 200, resp.get_data(as_text=True)
    assert cycle_status(_cycle(oid)) == "COMPLETED"


@WAYS
@pytest.mark.parametrize("who", [{}, {"role": "STAFF", "team": "CS"}, {"role": "STAFF", "team": "SALES"}])
def test_office_can_always_finish(client, finish, who) -> None:
    oid = _open_as(client)
    _assign(oid, "가짜담당")
    _login(client, **who)
    resp = finish(client, oid)
    assert resp.status_code == 200, resp.get_data(as_text=True)


def test_phone_keeps_the_button_and_shows_why_not(client, monkeypatch) -> None:
    oid = phone._as_site(client, monkeypatch)
    phone._login(client, monkeypatch, role="STAFF", team="CONSTRUCTION")  # 로그인 이름 '김시공', 기사는 빈칸
    html = phone._site(client, oid)
    assert phone._acts(html) == {"go"}, "단추는 두고(누르면 까닭을 본다) 보내기 단추만 뺀다"
    assert "data-asdone-deny" in html and "아직 정해지지 않아" in html
    assert "data-asleft-pick" not in html and "data-asleft-submit" not in html
    _assign(oid, "김시공")
    html = phone._site(client, oid)
    assert {"go", "submit"} <= phone._acts(html) and "data-asdone-deny" not in html
