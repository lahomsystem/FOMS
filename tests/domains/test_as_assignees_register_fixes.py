"""AS 기사 고르기 다듬기 — 설계서 2026-12-22-as-main-installer-visible §3.2 · §3.3 · §3.5 · §12.1 를 어긴 곳 여덟 군데.

같은 이름을 다시 고른 접수 · 시공팀 현장 접수 · 접수 알림 · 생산 단계 칸 고치기 · 지운 완료 줄 · 열린 차수의 지금 칸 ·
시공이 남은 단계의 접수 창 · 접수 뒤 화면 줄. 이름 · 주소는 지어낸 것.
"""
from __future__ import annotations

import copy
from pathlib import Path

import pytest
from flask import render_template

from foms.services.orders.as_assignees import build_history_line, note_assign_on_change
from foms.services.shipment.main_installers import MAIN_INSTALLERS_KEY
from tests.domains import test_construction_finish_completed as crew
from tests.domains.test_as_assignees_on_change import _as_tab
from tests.domains.test_as_cancel import _cancel, _login, _order, _reload

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(autouse=True)
def _no_push(monkeypatch):
    """시공팀 접수가 부르는 채널톡 보내기를 가짜로 바꾼다(실제 발송 금지)."""
    monkeypatch.setattr(crew.push_module, "run_manual_push", lambda *_a, **_kw: ({"success": True}, 200))


def _post_register(client, oid: int, **extra) -> dict:
    resp = client.post(f"/api/orders/{oid}/as/register", json={"as_content": "가짜 문짝 처짐", **extra})
    assert resp.status_code == 200, resp.get_data(as_text=True)
    return resp.get_json()


def _cycle(oid: int) -> dict:
    return _reload(oid).structured_data["as_lifecycle"]["cycles"][-1]


def _ship(oid: int) -> dict:
    return _reload(oid).structured_data["shipment"]


# ── 1. 지금 시공자와 같은 이름을 고른 접수 ──────────────────────────────────────

def test_picking_the_same_installer_still_records_main_and_first_assignee(client) -> None:
    _login(client)
    oid = _order(stage="COMPLETED")
    _post_register(client, oid, as_worker_names=["가짜기사"])
    shipment = _ship(oid)
    assert shipment["construction_workers"] == ["가짜기사"]
    assert shipment[MAIN_INSTALLERS_KEY] == ["가짜기사"]
    cycle = _cycle(oid)
    assert [e["names"] for e in cycle["assignees"]] == [["가짜기사"]]
    assert cycle["assignees"][0]["via"] == "register"
    assert cycle["pre_register"]["wrote_main_installers"] is True
    assert build_history_line(_reload(oid).structured_data) == "최초 가짜기사 › AS 가짜기사"


def test_cancel_after_same_name_pick_forgets_main(client) -> None:
    _login(client)
    oid = _order(stage="COMPLETED")
    _post_register(client, oid, as_worker_names=["가짜기사"])
    assert _cancel(client, oid).status_code == 200
    shipment = _ship(oid)
    assert MAIN_INSTALLERS_KEY not in shipment and shipment["construction_workers"] == ["가짜기사"]


# ── 2. 시공팀 현장 접수(닫고 접수) ──────────────────────────────────────────────

def test_crew_field_register_writes_main_and_first_assignee(client) -> None:
    worker = crew._login(client, crew._user())
    names = [worker.name, "가짜보조"]
    oid = crew._order("CONSTRUCTION", evidence=False, workers=names)
    body = _post_register(client, oid, source_screen="erp_construction_dashboard")
    assert body["main_flow_closed"] is True
    shipment = _ship(oid)
    assert shipment["construction_workers"] == names and shipment[MAIN_INSTALLERS_KEY] == names
    cycle = _cycle(oid)
    assert [e["names"] for e in cycle["assignees"]] == [names]
    assert cycle["assignees"][0]["via"] == "register"
    assert "construction_workers" not in cycle["pre_register"]  # 칸은 그대로라 되돌릴 이전 값이 없다
    assert body["as_worker_names"] == names


def test_cancel_after_crew_register_forgets_main(client) -> None:
    crew._login(client, crew._user())
    oid = crew._order("CONSTRUCTION", evidence=False)
    _post_register(client, oid, source_screen="erp_construction_dashboard")
    assert MAIN_INSTALLERS_KEY in _ship(oid)
    _login(client)  # 취소는 사무실 관리자가 한다
    assert _cancel(client, oid).status_code == 200
    assert MAIN_INSTALLERS_KEY not in _ship(oid)


def test_crew_register_on_held_order_writes_nothing(client) -> None:
    """음성 대조군 — 보류 주문은 닫지 않아 시공이 남았으니 본 시공자 · 차수 기록을 안 적는다."""
    crew._login(client, crew._user())
    oid = crew._order("CONSTRUCTION", held=True)
    _post_register(client, oid, source_screen="erp_construction_dashboard")
    assert MAIN_INSTALLERS_KEY not in _ship(oid)
    assert "assignees" not in _cycle(oid)


# ── 3. 고른 AS 기사에게 배정 알림 ───────────────────────────────────────────────

def test_register_notifies_newly_picked_technician(client, monkeypatch) -> None:
    import foms.api.cs.as_orders as as_orders

    calls: list[list[str]] = []
    monkeypatch.setattr(as_orders, "notify_installer_assigned",
                        lambda db, order, names, *, actor_user_id=None: calls.append(list(names)) or 0)
    _login(client)
    oid = _order(stage="COMPLETED")
    _post_register(client, oid, as_worker_names=["가짜이기복"])
    assert calls == [["가짜이기복"]]
    other = _order(stage="COMPLETED")
    _post_register(client, other)  # 안 고르면 칸만 비우니 새로 배정된 사람이 없다
    assert calls[-1] == []


def test_register_notifies_the_same_installer_picked_again(client, monkeypatch) -> None:
    """지금 시공자를 그대로 AS 기사로 골라도 알림이 간다(사장님 2026-12-23 "보내기"). 대조군 넷은 안 간다."""
    import foms.api.cs.as_orders as as_orders

    calls: list[list[str]] = []
    monkeypatch.setattr(as_orders, "notify_installer_assigned",
                        lambda db, order, names, *, actor_user_id=None: calls.append(list(names)) or 0)
    _login(client)
    oid = _order(stage="COMPLETED")
    body = {"as_content": "가짜 문짝 처짐", "as_worker_names": ["가짜기사"]}
    for _ in range(2):  # 같은 열쇠로 두 번 보내도 알림은 한 번
        resp = client.post(f"/api/orders/{oid}/as/register", json=body, headers={"Idempotency-Key": "fake-same-1"})
        assert resp.status_code == 200, resp.get_data(as_text=True)
    assert calls == [["가짜기사"], []]
    _post_register(client, oid, as_worker_names=["가짜기사"])       # 열린 건에 다시 접수
    _post_register(client, _order(stage="COMPLETED"))                # 기사를 안 고름
    _post_register(client, _order(stage="PRODUCTION"), as_worker_names=["가짜기사"])  # 시공이 남은 단계
    crew._login(client, crew._user())
    _post_register(client, crew._order("CONSTRUCTION", evidence=False), source_screen="erp_construction_dashboard")
    assert calls[2:] == [[], [], [], []]


# ── 4. 생산 단계에 받은 AS 뒤 시공자 칸 고치기 ──────────────────────────────────

def test_fixing_workers_during_production_as_leaves_no_cycle_record(client) -> None:
    _login(client)
    oid = _order(stage="PRODUCTION")
    _post_register(client, oid, as_worker_names=["가짜이기복"])
    _as_tab(client, oid, ["가짜김대수"])
    assert "assignees" not in _cycle(oid)


def test_note_on_change_skips_order_without_main_or_finished_build() -> None:
    old = {"shipment": {"construction_workers": ["하규섭"]},
           "as_lifecycle": {"current_cycle_id": "c1", "cycles": [{"cycle_id": "c1"}]}}
    new = copy.deepcopy(old)
    new["shipment"]["construction_workers"] = ["김대수"]
    assert note_assign_on_change(old, new, at="t", by_id=1, by="x", via="order") is False
    assert "assignees" not in new["as_lifecycle"]["cycles"][0]


# ── 5 · 6. 이력 한 줄 — 지운 완료 줄 · 열린 차수의 지금 칸 ───────────────────────

def _sd(workers: list[str], logs: list[dict]) -> dict:
    return {"shipment": {"construction_workers": workers, MAIN_INSTALLERS_KEY: ["고동일"], "as_log": logs},
            "as_lifecycle": {"current_cycle_id": "c1",
                             "cycles": [{"cycle_id": "c1", "assignees": [{"names": ["이기복"], "via": "register"}]}]}}


def test_deleted_completion_line_is_not_in_history() -> None:
    gone = {"type": "completion", "cycle_id": "c1", "by": "최취소", "deleted": True}
    assert build_history_line(_sd(["이기복"], [gone])) == "최초 고동일 › AS 이기복"
    kept = dict(gone, deleted=False)
    assert build_history_line(_sd(["이기복"], [kept])) == "최초 고동일 › AS 이기복 · 최취소"  # 대조군


def test_open_cycle_shows_current_workers_as_newest_name() -> None:
    assert build_history_line(_sd(["김대수"], [])) == "최초 고동일 › AS 이기복 · 김대수"
    assert build_history_line(_sd(["이기복"], [])) == "최초 고동일 › AS 이기복"  # 마지막 기록과 같으면 그대로


# ── 7. 시공이 남은 단계의 접수 창 ───────────────────────────────────────────────

@pytest.mark.parametrize(("stage", "expected"), [("PRODUCTION", []), ("COMPLETED", ["가짜이기복"])])
def test_response_reports_technician_actually_recorded(client, stage, expected) -> None:
    _login(client)
    oid = _order(stage=stage)
    body = _post_register(client, oid, as_worker_names=["가짜이기복"])
    assert body["as_worker_names"] == expected
    assert body["as_main_names"] == ["가짜기사"]  # 본 시공자 칸이 없으면 지금 시공자 칸을 보인다(main_names)


@pytest.mark.parametrize("tpl", ["orders/partials/erp_order_tab.html", "orders/partials/erp_order_tab_mobile.html"],
                         ids=["pc", "mobile"])
def test_receive_modal_carries_stages_that_hide_the_field(client, tpl) -> None:
    _login(client)
    oid = _order(stage="PRODUCTION")
    from app import app
    with app.test_request_context("/"):
        html = render_template(tpl, order=_reload(oid), erp_order_enabled=True)
    marker = 'id="as-receive-worker-wrap" data-kept-stages=\''
    assert marker in html
    stages = html.split(marker, 1)[1].split("'", 1)[0]
    for code in ("PRODUCTION", "CONSTRUCTION", "DRAWING", "CONFIRM"):
        assert f'"{code}"' in stages
    assert '"COMPLETED"' not in stages


def test_shared_js_hides_field_and_skips_names_in_kept_stages() -> None:
    js = (ROOT / "static/js/orders/erp-order-shared.js").read_text(encoding="utf-8")
    assert "wrap.dataset.keptStages" in js
    assert "erpToggleAsReceiveBlock('as-receive-worker-wrap', mode !== 'edit' && !erpAsReceiveWorkersKept())" in js
    assert "(window.__erpAsReceiveMode === 'edit' || erpAsReceiveWorkersKept())" in js


# ── 8. 접수 뒤 화면 줄을 새로 고침 없이 ─────────────────────────────────────────

def test_shared_js_refreshes_owner_lines_after_register() -> None:
    js = (ROOT / "static/js/orders/erp-order-shared.js").read_text(encoding="utf-8")
    assert "erpApplyAsOwnersAfterRegister(regData);" in js
    body = js.split("function erpApplyAsOwnersAfterRegister(data) {", 1)[1].split("\n}\n", 1)[0]
    assert "label.textContent = 'AS 기사';" in body
    assert "mainNames.textContent = names.join(', ') || '미정';" in body
    assert "data.as_history_line" in body and "data.as_main_names" in body
    assert "innerHTML" not in body
