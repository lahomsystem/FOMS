"""AS 건 '시공 잘못' 표시 — POST /api/orders/<id>/as/fault 와 접수 때 표시(설계서 2026-12-15-as-main-installer-and-as-pay §2.6).

고정하는 것: 켜기 · 끄기 · 같은 값 다시 보내기(기록 줄 안 늘어남) · 완료된 건도 고침 · 없는 건 404 · 건 번호 빠짐 / 값 이상 400 ·
권한 없는 팀 403 · 로그인 안 하면 401 · 바뀔 때마다 AS 기록에 한 줄 · 접수 창이 보낸 installer_fault 가 새 건에 적힌다.
이름 · 주소는 지어낸 것.
"""
from __future__ import annotations

from foms.services.orders.as_fault import is_fault
from tests.domains.test_as_cancel import _login, _order, _register, _reload


def _cycles(order_id: int) -> list[dict]:
    return list((_reload(order_id).structured_data.get("as_lifecycle") or {}).get("cycles") or [])


def _fault(client, order_id: int, cycle_id, value):
    return client.post(f"/api/orders/{order_id}/as/fault", json={"cycle_id": cycle_id, "value": value})


def _fault_lines(order_id: int) -> list[dict]:
    log = (_reload(order_id).structured_data.get("shipment") or {}).get("as_log") or []
    return [e for e in log if "시공자 직접 처리" in str(e.get("text") or "")]


def _finish(client, oid: int) -> None:
    """접수한 AS 를 시작 → 완료까지 보낸다."""
    start = client.post(f"/api/orders/{oid}/as/start", json={"reason": "방문", "description": "가짜 수리"})
    assert start.status_code == 200, start.get_data(as_text=True)
    done = client.post(f"/api/orders/{oid}/as/complete", json={"note": "처리 완료"})
    assert done.status_code == 200, done.get_data(as_text=True)


def _registered(client) -> tuple[int, str]:
    _login(client)
    oid = _order(stage="COMPLETED")
    _register(client, oid, "가짜 문짝 처짐")
    return oid, _cycles(oid)[-1]["cycle_id"]


def test_fault_on_then_off_writes_the_mark_and_one_log_line_each(client) -> None:
    oid, cid = _registered(client)
    resp = _fault(client, oid, cid, True)
    body = resp.get_json()
    assert resp.status_code == 200 and body["success"] is True and body["error"] is None
    assert body["data"]["cycle_id"] == cid and body["data"]["installer_fault"] is True
    cycle = _cycles(oid)[-1]
    assert is_fault(cycle) and cycle["installer_fault"]["by"] and cycle["installer_fault"]["at"]
    assert len(_fault_lines(oid)) == 1

    resp = _fault(client, oid, cid, False)
    assert resp.status_code == 200 and resp.get_json()["data"]["installer_fault"] is False
    assert not is_fault(_cycles(oid)[-1])
    assert len(_fault_lines(oid)) == 2


def test_same_value_again_adds_no_log_line(client) -> None:
    oid, cid = _registered(client)
    assert _fault(client, oid, cid, True).status_code == 200
    again = _fault(client, oid, cid, True)
    assert again.status_code == 200 and again.get_json()["data"]["installer_fault"] is True
    assert len(_fault_lines(oid)) == 1


def test_completed_case_can_be_edited(client) -> None:
    oid, cid = _registered(client)
    _finish(client, oid)
    assert _cycles(oid)[-1].get("completed_date")
    assert _fault(client, oid, cid, True).status_code == 200
    assert is_fault(_cycles(oid)[-1])


def test_older_case_log_line_is_stamped_with_that_case(client) -> None:
    oid, first_id = _registered(client)
    _finish(client, oid)
    _register(client, oid, "둘째 가짜 증상")
    second_id = _cycles(oid)[-1]["cycle_id"]
    assert second_id != first_id
    assert _fault(client, oid, first_id, True).status_code == 200
    assert is_fault(_cycles(oid)[0]) and not is_fault(_cycles(oid)[-1])
    assert _fault_lines(oid)[-1]["cycle_id"] == first_id


def test_bad_requests(client) -> None:
    oid, cid = _registered(client)
    assert _fault(client, oid, "no-such-cycle", True).status_code == 404
    assert _fault(client, oid, None, True).status_code == 400
    assert _fault(client, oid, cid, "maybe").status_code == 400
    assert _fault(client, oid, cid, None).status_code == 400
    assert _fault(client, 99999999, cid, True).status_code == 404
    assert not is_fault(_cycles(oid)[-1])


def test_order_without_cycle_record_is_404(client) -> None:
    _login(client)
    oid = _order(stage="CS")
    assert _fault(client, oid, "c1", True).status_code == 404


def test_no_login_and_no_permission(client) -> None:
    oid, cid = _registered(client)
    with client.session_transaction() as sess:
        sess.clear()
    assert _fault(client, oid, cid, True).status_code in (401, 302)
    _login(client, role="STAFF", team="PRODUCTION")
    resp = _fault(client, oid, cid, True)
    assert resp.status_code == 403 and resp.get_json()["success"] is False
    assert not is_fault(_cycles(oid)[-1])


def test_register_payload_writes_the_mark_on_the_new_case(client) -> None:
    _login(client)
    oid = _order(stage="COMPLETED")
    _register(client, oid, "가짜 증상", installer_fault=True)
    assert is_fault(_cycles(oid)[-1])
    assert _cycles(oid)[-1]["installer_fault"]["by"]


def test_register_without_the_flag_leaves_no_mark(client) -> None:
    _login(client)
    oid = _order(stage="COMPLETED")
    _register(client, oid, "가짜 증상")
    assert "installer_fault" not in _cycles(oid)[-1]
    _register(client, oid, "다시 고쳐 쓴 증상", installer_fault="false")
    assert "installer_fault" not in _cycles(oid)[-1]


def test_reregistering_an_open_case_does_not_write_the_mark(client) -> None:
    _login(client)
    oid = _order(stage="COMPLETED")
    _register(client, oid, "가짜 증상")
    _register(client, oid, "열린 건 다시 접수", installer_fault=True)
    assert len(_cycles(oid)) == 1 and not is_fault(_cycles(oid)[-1])


def test_round_chart_summary_carries_the_mark(client) -> None:
    from foms.services.orders.as_cycle_view import cycle_summary
    oid, cid = _registered(client)
    sd = _reload(oid).structured_data
    assert cycle_summary(sd, _cycles(oid)[-1])["installer_fault"] is False
    assert _fault(client, oid, cid, True).status_code == 200
    sd = _reload(oid).structured_data
    assert cycle_summary(sd, _cycles(oid)[-1])["installer_fault"] is True


def test_accounting_user_without_erp_edit_can_mark_fault(client, monkeypatch) -> None:
    """정산 화면 회계 담당자도 고친다(사장님 "둘 다") — ERP 수정 권한이 없어도 회계면 된다."""
    import foms.api.cs.as_fault_routes as routes

    monkeypatch.setattr(routes, "can_edit_erp", lambda _u: False)
    monkeypatch.setattr(routes, "is_accounting_or_admin", lambda _u: True)
    oid, cycle_id = _registered(client)
    resp = client.post(f"/api/orders/{oid}/as/fault", json={"cycle_id": cycle_id, "value": True})
    assert resp.status_code == 200, resp.get_data(as_text=True)
    monkeypatch.setattr(routes, "is_accounting_or_admin", lambda _u: False)
    resp = client.post(f"/api/orders/{oid}/as/fault", json={"cycle_id": cycle_id, "value": False})
    assert resp.status_code == 403


def test_response_carries_fresh_summary_cell(client) -> None:
    """표시를 바꾸면 응답에 'AS 내용' 요약 칸이 새로 그려져 온다 — 방금 남은 기록 한 줄이 바로 보인다."""
    oid, cid = _registered(client)
    html = _fault(client, oid, cid, True).get_json()["data"]["cell_html"]
    assert "as-tl-cell" in html and "시공자 직접 처리로 표시함" in html
    html = _fault(client, oid, cid, False).get_json()["data"]["cell_html"]
    assert "시공자 직접 처리 표시를 풀었음" in html
