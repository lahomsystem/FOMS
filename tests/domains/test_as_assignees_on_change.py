"""AS 접수 뒤 기사를 바꾸는 길 셋(AS 탭 · 출고 화면 · 주문 화면)이 열린 차수 이력에 새 이름을 잇는다.

설계서 2026-12-22-as-main-installer-visible U3. 이름 · 주소는 지어낸 것.
"""
from __future__ import annotations

import copy
from pathlib import Path

import pytest

from foms.services.orders.as_assignees import build_history_line
from tests.domains.test_as_cancel import _login, _order, _register, _reload

_ROOT = Path(__file__).resolve().parents[2]


def _received(client) -> int:
    """시공(고동일) → 접수(이기복) 까지 만든 주문."""
    _login(client)
    oid = _order(stage="COMPLETED", sd_extra={"shipment": {"construction_workers": ["가짜고동일"]}})
    _register(client, oid, "접수", as_worker_names=["가짜이기복"])
    return oid


def _as_tab(client, oid: int, names: list[str]) -> None:
    resp = client.post("/api/update_order_field",
                       json={"order_id": oid, "field": "construction_workers", "value": names})
    assert resp.status_code == 200, resp.get_data(as_text=True)


def _shipment_screen(client, oid: int, names: list[str]) -> None:
    resp = client.post(f"/api/erp/shipment/update/{oid}", json={"construction_workers": names})
    assert resp.status_code == 200, resp.get_data(as_text=True)


def _order_screen(client, oid: int, names: list[str]) -> None:
    sd = copy.deepcopy(_reload(oid).structured_data)
    sd["shipment"]["construction_workers"] = names
    sd["parties"]["customer"]["phone"] = "010-0000-0000"
    sd["site"] = {"address_full": "가짜시 가짜로 1", "address_main": "가짜시 가짜로 1"}
    sd["items"] = [{"product_name": "가짜장", "price": 0}]
    resp = client.put(f"/api/orders/{oid}/structured", json={"structured_data": sd})
    assert resp.status_code == 200, resp.get_data(as_text=True)


def _assignees(oid: int) -> list[dict]:
    return _reload(oid).structured_data["as_lifecycle"]["cycles"][0].get("assignees") or []


_ROUTES = [("as_tab", _as_tab), ("shipment", _shipment_screen), ("order", _order_screen)]


@pytest.mark.parametrize(("via", "change"), _ROUTES)
def test_change_after_reception_is_appended_to_open_cycle(client, via, change) -> None:
    oid = _received(client)
    assert [e["names"] for e in _assignees(oid)] == [["가짜이기복"]]
    change(client, oid, ["가짜김대수"])
    entries = _assignees(oid)
    assert [e["names"] for e in entries] == [["가짜이기복"], ["가짜김대수"]]
    assert entries[-1]["via"] == via and entries[-1]["by"]
    assert build_history_line(_reload(oid).structured_data) == "최초 가짜고동일 › AS 가짜이기복 · 가짜김대수"  # 한 차수 안 — 설계서 §3.5


@pytest.mark.parametrize(("via", "change"), _ROUTES)
def test_same_name_save_appends_nothing(client, via, change) -> None:
    oid = _received(client)
    change(client, oid, ["가짜이기복"])
    assert [e["names"] for e in _assignees(oid)] == [["가짜이기복"]]
    change(client, oid, ["가짜김대수"])
    change(client, oid, ["가짜김대수"])
    assert [e["names"] for e in _assignees(oid)] == [["가짜이기복"], ["가짜김대수"]]


@pytest.mark.parametrize(("via", "change"), _ROUTES)
def test_no_open_cycle_leaves_no_trace(client, via, change) -> None:
    """음성 대조군 — AS 를 안 받은(본 시공 중) 주문은 기사를 바꿔도 차수 이력이 안 생긴다."""
    _login(client)
    oid = _order(stage="CONSTRUCTION", sd_extra={"schedule": {"construction": {"date": "2026-11-20"}}})
    change(client, oid, ["가짜다른기사"])
    assert "as_lifecycle" not in _reload(oid).structured_data
    assert build_history_line(_reload(oid).structured_data) == ""


def test_finished_cycle_is_not_touched(client) -> None:
    oid = _received(client)
    resp = client.post("/api/update_order_field",
                       json={"order_id": oid, "field": "as_completed_date", "value": "2026-11-05"})
    assert resp.status_code == 200, resp.get_data(as_text=True)
    _as_tab(client, oid, ["가짜김대수"])
    assert [e["names"] for e in _assignees(oid)] == [["가짜이기복"]]


def test_three_write_paths_call_the_note_function() -> None:
    """호출부 목록 — 새 기사 쓰기 길이 생기면 여기도 등재해야 한다."""
    expected = {
        "foms/api/orders/field_update.py": "as_tab",
        "foms/services/shipment/writer.py": "shipment",
        "foms/api/erp_orders_structured.py": "order",
    }
    for rel, via in expected.items():
        text = (_ROOT / rel).read_text(encoding="utf-8")
        assert "note_assign_on_change(" in text and f'via="{via}"' in text.replace("'", '"'), rel
