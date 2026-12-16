"""출고 줄에 기사를 넣으면 그 줄에 묶인 AS 도 같은 기사가 된다(2026-12-16 사장님 핫픽스).

AS 탭에서 출고 일정에 묶은 뒤(출고 시공자 없음) 출고 탭에서 기사를 넣으면, 묶인 AS 시공자도 같게 바뀌어
출고 표에서 같은 기사 묶음에 선다. 넣은 뒤 AS 시공자를 손으로 바꿨으면 건드리지 않는다.
"""
from __future__ import annotations

from tests.domains.test_shipment_as_recommendations import (
    _apply,
    _as_names,
    _cancel,
    _login_cs_staff,
    _make_as_order_with_cycle,
    _make_ship_kst_today,
    _set_as_names_direct,
    _set_ship_names_via_api,
    _ship_recommendations,
)


def test_ship_workers_after_link_flow_to_linked_as(client) -> None:
    """출고 이름 없음 → 묶기 → 출고에 김대수 → AS 도 김대수, 다시 바꾸면 따라 바뀜, 취소하면 원래대로."""
    user = _login_cs_staff(client, "ship-linked-as-sync")
    ship_id, _ = _make_ship_kst_today()
    as_id = _make_as_order_with_cycle(user.id)
    _apply(client, ship_id, as_id)
    assert not _as_names(as_id)

    _set_ship_names_via_api(client, ship_id, ["김대수"])
    assert _as_names(as_id) == ["김대수"]
    assert _ship_recommendations(ship_id)[0]["applied_names"] == ["김대수"]

    _set_ship_names_via_api(client, ship_id, ["강민경", "김대수"])
    assert _as_names(as_id) == ["강민경", "김대수"]

    _cancel(client, ship_id, as_id)
    assert not _as_names(as_id)


def test_ship_workers_skip_as_changed_by_hand(client) -> None:
    """묶은 뒤 AS 시공자를 손으로 바꿨으면 출고 기사를 넣어도 AS 는 그대로."""
    user = _login_cs_staff(client, "ship-linked-as-manual")
    ship_id, _ = _make_ship_kst_today()
    as_id = _make_as_order_with_cycle(user.id)
    _apply(client, ship_id, as_id)
    _set_as_names_direct(as_id, ["영희"])

    _set_ship_names_via_api(client, ship_id, ["김대수"])
    assert _as_names(as_id) == ["영희"]
