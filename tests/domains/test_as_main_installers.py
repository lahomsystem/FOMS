"""본 시공자 칸 — AS 접수가 시공자 칸을 비워도 처음 시공한 사람이 남는다(설계서 2026-12-15-as-main-installer-and-as-pay §2.1).

이름 · 주소는 지어낸 것.
"""
from __future__ import annotations

from tests.support.ship_assign_paths import (
    MAIN_INSTALLERS_KEY,
    MAIN_ITEM_WORKERS_KEY,
    MAIN_UNTIL_KEY,
    forget_main,
    main_applies,
    main_names,
    main_view,
    related_names,
    remember_main,
)
from tests.domains.test_as_cancel import _cancel, _login, _order, _register, _reload
from tests.domains.test_as_cancel_restore import _edit_sd


def test_remember_main_writes_once_and_copies_item_map() -> None:
    shipment: dict = {"construction_workers": []}
    assert remember_main(shipment, ["가짜본기사"], {"u1": ["가짜본기사"]}) is True
    assert shipment[MAIN_INSTALLERS_KEY] == ["가짜본기사"]
    assert shipment[MAIN_ITEM_WORKERS_KEY] == {"u1": ["가짜본기사"]}
    # 두 번째 AS 때 칸의 이름(AS 담당)으로 덮지 않는다.
    assert remember_main(shipment, ["가짜AS기사"], None) is False
    assert shipment[MAIN_INSTALLERS_KEY] == ["가짜본기사"]
    # 빈 값은 적지 않는다.
    empty: dict = {}
    assert remember_main(empty, [], None) is False and MAIN_INSTALLERS_KEY not in empty


def test_readers_fall_back_to_the_current_workers() -> None:
    plain = {"shipment": {"construction_workers": ["가짜기사"]}}
    assert main_names(plain) == ["가짜기사"] and main_view(plain) is plain
    after_as = {"shipment": {"construction_workers": ["가짜AS기사"], MAIN_INSTALLERS_KEY: ["가짜본기사"],
                             "item_workers": {"u1": ["가짜AS기사"]}}}
    assert main_names(after_as) == ["가짜본기사"]
    assert related_names(after_as) == ["가짜AS기사", "가짜본기사"]
    view = main_view(after_as)
    assert view["shipment"]["construction_workers"] == ["가짜본기사"] and "item_workers" not in view["shipment"]
    assert after_as["shipment"]["construction_workers"] == ["가짜AS기사"]  # 원본은 그대로


def test_register_after_completion_keeps_the_main_installer_and_cancel_drops_it(client) -> None:
    _login(client)
    oid = _order(stage="COMPLETED")
    _register(client, oid, "첫 AS 글")
    first = _reload(oid).structured_data["shipment"]
    assert first["construction_workers"] == [] and first[MAIN_INSTALLERS_KEY] == ["가짜기사"]

    assert _cancel(client, oid).status_code == 200
    back = _reload(oid).structured_data["shipment"]
    assert back["construction_workers"] == ["가짜기사"] and MAIN_INSTALLERS_KEY not in back


def test_second_reception_does_not_overwrite_the_main_installer(client) -> None:
    _login(client)
    oid = _order(stage="COMPLETED")
    _register(client, oid, "첫 AS 글")
    resp = client.post("/api/update_order_field",
                       json={"order_id": oid, "field": "as_completed_date", "value": "2026-11-05"})
    assert resp.status_code == 200, resp.get_data(as_text=True)
    _edit_sd(oid, lambda sd: sd["shipment"].update(construction_workers=["가짜AS기사"]))

    _register(client, oid, "둘째 AS 글")
    shipment = _reload(oid).structured_data["shipment"]
    assert shipment["construction_workers"] == [] and shipment[MAIN_INSTALLERS_KEY] == ["가짜기사"]
    # 둘째 건 취소는 첫 건이 적은 본 시공자 칸을 지우지 않는다.
    assert _cancel(client, oid).status_code == 200
    assert _reload(oid).structured_data["shipment"][MAIN_INSTALLERS_KEY] == ["가짜기사"]


def test_reception_while_still_building_leaves_no_main_installer(client) -> None:
    _login(client)
    oid = _order(stage="CONSTRUCTION")
    _register(client, oid, source_screen="erp_construction_dashboard")
    shipment = _reload(oid).structured_data["shipment"]
    assert shipment["construction_workers"] == ["가짜기사"] and MAIN_INSTALLERS_KEY not in shipment


def test_main_applies_only_up_to_the_reception_day() -> None:
    shipment: dict = {"construction_workers": []}
    assert remember_main(shipment, ["가짜본기사"], None, "2026-12-10") is True
    assert shipment[MAIN_UNTIL_KEY] == "2026-12-10"
    sd = {"shipment": {**shipment, "construction_workers": ["가짜재시공기사"]}}
    assert main_applies(sd, "2026-12-03") and main_applies(sd, "2026-12-10") and main_applies(sd, None)
    assert main_applies(sd, "2026-12-11") is False
    assert main_view(sd, "2026-12-11") is sd and main_view(sd, "2026-12-10")["shipment"]["construction_workers"] == ["가짜본기사"]
    # 접수 날이 없는 옛 칸은 모든 날에 쓴다. 칸을 지우면 접수 날도 같이 지운다.
    assert main_applies({"shipment": {MAIN_INSTALLERS_KEY: ["가짜본기사"]}}, "2027-01-01") is True
    forget_main(shipment)
    assert MAIN_INSTALLERS_KEY not in shipment and MAIN_UNTIL_KEY not in shipment
