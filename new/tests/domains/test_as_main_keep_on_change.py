"""시공 완료 전에 받은 AS — 그 뒤 시공자 칸을 바꾸면 바꾸기 전 이름이 본 시공자 칸에 남는다(2026-12-18, 6021 박원영).

시공 완료를 안 누른 채 AS 를 받으면 접수가 시공자 칸을 비우지 않아 본 시공자 칸이 안 적힌다. 그 뒤 출고 화면 · 주문 화면 ·
칸 하나 고치기로 시공자를 AS 나갈 사람으로 바꾸면 본 시공자 이름이 사라졌다. 이름 · 주소는 지어낸 것.
"""
from __future__ import annotations

import copy

from foms.services.shipment.main_installers import MAIN_INSTALLERS_KEY, MAIN_UNTIL_KEY, keep_main_on_change
from foms.services.shipment.writer import apply_shipment_settings
from tests.domains.test_as_cancel import _login, _order, _register, _reload
from tests.domains.test_as_cancel_restore import _edit_sd


def _sd(*, built: str = "2026-12-11", received: str | None = "2026-12-14", workers=("가짜본기사",)) -> dict:
    sd: dict = {"shipment": {"construction_workers": list(workers)},
                "schedule": {"construction": {"date": built}}}
    if received:
        sd["as_lifecycle"] = {"cycles": [{"cycle_id": "c1", "received_date": received}], "current_cycle_id": "c1"}
    return sd


def _changed(old: dict, names: list[str]) -> dict:
    new = copy.deepcopy(old)
    new["shipment"]["construction_workers"] = names
    return new


def test_change_after_as_keeps_the_before_name_with_reception_day() -> None:
    old = _sd()
    new = _changed(old, ["가짜AS기사"])
    assert keep_main_on_change(old, new) is True
    assert new["shipment"][MAIN_INSTALLERS_KEY] == ["가짜본기사"]
    assert new["shipment"][MAIN_UNTIL_KEY] == "2026-12-14"
    assert new["shipment"]["construction_workers"] == ["가짜AS기사"]  # 지금 칸(AS 담당)은 그대로


def test_no_write_without_as_or_before_main_construction_or_same_names() -> None:
    # AS 를 안 받은 주문 — 시공팀 바로잡기.
    old = _sd(received=None)
    new = _changed(old, ["가짜다른기사"])
    assert keep_main_on_change(old, new) is False and MAIN_INSTALLERS_KEY not in new["shipment"]
    # 본 시공일이 AS 접수 날 뒤 — 아직 본 시공 전이라 그 이름은 본 시공자가 아니다.
    old = _sd(built="2026-12-20")
    new = _changed(old, ["가짜다른기사"])
    assert keep_main_on_change(old, new) is False
    # 이름이 그대로면 적지 않는다.
    old = _sd()
    new = _changed(old, ["가짜본기사"])
    assert keep_main_on_change(old, new) is False
    # 이미 본 시공자 칸이 있으면 덮지 않는다(두 번째 AS 담당 바꾸기).
    old = _sd(workers=("가짜AS기사",))
    old["shipment"][MAIN_INSTALLERS_KEY] = ["가짜본기사"]
    new = _changed(old, ["가짜AS기사둘"])
    assert keep_main_on_change(old, new) is False and new["shipment"][MAIN_INSTALLERS_KEY] == ["가짜본기사"]


def test_shipment_screen_writer_keeps_the_main_installer() -> None:
    old = _sd()
    new = apply_shipment_settings(old, {"construction_workers": ["가짜AS기사"]})
    assert new["shipment"][MAIN_INSTALLERS_KEY] == ["가짜본기사"]
    assert MAIN_INSTALLERS_KEY not in old["shipment"]  # 원본은 그대로


def _as_while_building(client) -> int:
    """시공 완료를 안 누른 채(시공 단계) AS 를 받은 주문 — 본 시공일은 접수 날보다 앞."""
    _login(client)
    oid = _order(stage="CONSTRUCTION", sd_extra={"schedule": {"construction": {"date": "2026-11-20"}}})
    _register(client, oid)
    assert MAIN_INSTALLERS_KEY not in _reload(oid).structured_data["shipment"]
    return oid


def test_shipment_update_api_after_as_keeps_the_main_installer(client) -> None:
    oid = _as_while_building(client)
    resp = client.post(f"/api/erp/shipment/update/{oid}", json={"construction_workers": ["가짜AS기사"]})
    assert resp.status_code == 200, resp.get_data(as_text=True)
    shipment = _reload(oid).structured_data["shipment"]
    assert shipment["construction_workers"] == ["가짜AS기사"]
    assert shipment[MAIN_INSTALLERS_KEY] == ["가짜기사"]


def test_field_update_api_after_as_keeps_the_main_installer(client) -> None:
    oid = _as_while_building(client)
    resp = client.post("/api/update_order_field",
                       json={"order_id": oid, "field": "construction_workers", "value": ["가짜AS기사"]})
    assert resp.status_code == 200, resp.get_data(as_text=True)
    shipment = _reload(oid).structured_data["shipment"]
    assert shipment["construction_workers"] == ["가짜AS기사"]
    assert shipment[MAIN_INSTALLERS_KEY] == ["가짜기사"]


def test_order_form_save_after_as_keeps_the_main_installer(client) -> None:
    oid = _as_while_building(client)
    sd = copy.deepcopy(_reload(oid).structured_data)
    sd["shipment"]["construction_workers"] = ["가짜AS기사"]
    # 폼이 보내는 필수 칸(전화번호 · 주소 · 제품명).
    sd["parties"]["customer"]["phone"] = "010-0000-0000"
    sd["site"] = {"address_full": "가짜시 가짜로 1", "address_main": "가짜시 가짜로 1"}
    sd["items"] = [{"product_name": "가짜장", "price": 0}]
    resp = client.put(f"/api/orders/{oid}/structured", json={"structured_data": sd})
    assert resp.status_code == 200, resp.get_data(as_text=True)
    shipment = _reload(oid).structured_data["shipment"]
    assert shipment["construction_workers"] == ["가짜AS기사"]
    assert shipment[MAIN_INSTALLERS_KEY] == ["가짜기사"]


def test_order_form_save_before_any_as_changes_nothing_else(client) -> None:
    """음성 대조군 — AS 를 안 받은 주문은 시공자를 바꿔도 본 시공자 칸이 안 생긴다."""
    _login(client)
    oid = _order(stage="CONSTRUCTION", sd_extra={"schedule": {"construction": {"date": "2026-11-20"}}})
    _edit_sd(oid, lambda sd: None)
    resp = client.post(f"/api/erp/shipment/update/{oid}", json={"construction_workers": ["가짜다른기사"]})
    assert resp.status_code == 200, resp.get_data(as_text=True)
    assert MAIN_INSTALLERS_KEY not in _reload(oid).structured_data["shipment"]


def test_ledger_backfill_restores_the_name_cleared_after_as(client) -> None:
    """옛 주문 되살리기(--from-ledger) — AS 접수 뒤 처음 바뀐 시공자 칸의 바꾸기 전 이름을 본 시공자 칸에 적는다."""
    import datetime

    from scripts.maintenance.backfill_main_installers import ledger_plan_for, run_from_ledger
    from db import db_session
    from models import OrderEvent, OrderFieldChange

    _login(client)
    oid = _order(stage="CONSTRUCTION", sd_extra={"schedule": {"construction": {"date": "2026-11-20"}}})
    _register(client, oid)
    # 이 기능 전처럼 본 시공자 칸 없이 시공자 칸만 바뀐 주문을 만든다.
    _edit_sd(oid, lambda sd: sd["shipment"].update(construction_workers=["가짜AS기사"]))
    registered = db_session.query(OrderEvent).filter_by(order_id=oid, event_type="AS_REGISTERED").one().created_at
    db_session.add(OrderFieldChange(change_set_id="00000000-0000-0000-0000-000000000001", order_id=oid,
                                    path="shipment.construction_workers", path_template="shipment.construction_workers",
                                    op="clear", before_value='["가짜기사"]', after_value=None,
                                    created_at=registered + datetime.timedelta(minutes=5)))
    db_session.commit()

    assert run_from_ledger(db_session, order_id=oid)["found"] == 1  # 미리 보기는 쓰지 않는다
    assert MAIN_INSTALLERS_KEY not in _reload(oid).structured_data["shipment"]
    stats = run_from_ledger(db_session, apply=True, order_id=oid)
    assert stats == {"found": 1, "written": 1}
    shipment = _reload(oid).structured_data["shipment"]
    assert shipment[MAIN_INSTALLERS_KEY] == ["가짜기사"] and shipment["construction_workers"] == ["가짜AS기사"]
    assert run_from_ledger(db_session, apply=True, order_id=oid)["found"] == 0  # 두 번 돌려도 같다

    # 본 시공일이 접수 날 뒤면(본 시공 전) 대상이 아니다.
    later = {"schedule": {"construction": {"date": "2099-01-01"}}}
    assert ledger_plan_for(later, registered, '["가짜기사"]') is None


def test_ledger_backfill_skips_spacing_fixes_and_glued_names() -> None:
    from scripts.maintenance.backfill_main_installers import is_spacing_fix, looks_glued

    assert is_spacing_fix('["가짜일가짜이"]', '["가짜일", "가짜이"]') is True
    assert is_spacing_fix('["가짜기사"]', '["가짜AS기사"]') is False
    assert is_spacing_fix('["가짜기사"]', None) is False  # 비운 기록은 바꾼 것
    assert looks_glued(["최가짜이가짜"]) is True
    assert looks_glued(["가짜기사", "위드가짜(시스템행거)", "1-가짜일"]) is False
