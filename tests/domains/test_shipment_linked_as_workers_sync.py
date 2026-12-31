"""출고 줄에 기사를 넣으면 그 줄에 묶인 AS 도 같은 기사가 된다(2026-12-16 사장님 핫픽스).

AS 탭에서 출고 일정에 묶은 뒤(출고 시공자 없음) 출고 탭에서 기사를 넣으면, 묶인 AS 시공자도 같게 바뀌어
출고 표에서 같은 기사 묶음에 선다. 넣은 뒤 AS 시공자를 손으로 바꿨으면 건드리지 않는다.
"""
from __future__ import annotations

import copy

from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from foms.services.shipment.as_recommendation_sync import sync_linked_as_workers
from models import Order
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


def _save_names(client, ship_id: int, names: list[str], version: int):
    """이름판처럼 읽어 둔 판 번호를 함께 보낸다."""
    return client.post(f"/api/erp/shipment/update/{ship_id}",
                       json={"construction_workers": names, "settings_version": version})


def _version(order_id: int) -> int:
    db_session.expire_all()
    return db_session.get(Order, order_id).mutation_version


def test_next_save_goes_through_after_linked_as_follows(client) -> None:
    """묶인 AS 가 둘이어도 답의 판 번호가 저장된 것과 같아, 이름을 이어서 골라도 409 가 나지 않는다."""
    user = _login_cs_staff(client, "ship-linked-as-version")
    ship_id, _ = _make_ship_kst_today()
    as_ids = [_make_as_order_with_cycle(user.id) for _ in range(2)]
    for as_id in as_ids:
        _apply(client, ship_id, as_id)

    first = _save_names(client, ship_id, ["김대수"], _version(ship_id))
    assert first.status_code == 200, first.get_json()
    assert [_as_names(as_id) for as_id in as_ids] == [["김대수"], ["김대수"]]
    assert first.get_json()["data"]["version"] == _version(ship_id)

    second = _save_names(client, ship_id, ["김대수", "강민경"], first.get_json()["data"]["version"])
    assert second.status_code == 200, second.get_json()
    assert second.get_json()["data"]["version"] == _version(ship_id)


def test_someone_elses_save_in_between_still_blocks_next_save(client) -> None:
    """저장과 AS 맞추기 사이에 남이 저장했으면 판 번호가 따라가지 않아, 다음 저장이 409 로 막힌다."""
    user = _login_cs_staff(client, "ship-linked-as-between")
    actor_id = user.id
    ship_id, _ = _make_ship_kst_today()
    as_id = _make_as_order_with_cycle(actor_id)
    _apply(client, ship_id, as_id)
    mine = _version(ship_id)
    others = client.post(f"/api/erp/shipment/update/{ship_id}", json={"construction_time": "오후 1시"})
    assert others.status_code == 200
    ship = db_session.get(Order, ship_id)
    sd = copy.deepcopy(ship.structured_data)
    sd["shipment"]["construction_workers"] = ["김대수"]
    ship.structured_data = sd
    flag_modified(ship, "structured_data")
    db_session.commit()

    changed, version = sync_linked_as_workers(
        db_session, ship_order=db_session.get(Order, ship_id), actor_user_id=actor_id, saved_version=mine)
    assert (changed, version) == ([as_id], mine)
    assert _save_names(client, ship_id, ["강민경"], version).status_code == 409


def test_save_without_version_tells_version_before_and_after(client) -> None:
    """번호 없이 저장한 답도 이 저장 앞뒤의 판 번호를 알려, 화면이 제 번호를 올리고 이어서 저장할 수 있다."""
    _login_cs_staff(client, "ship-base-version")
    ship_id, _ = _make_ship_kst_today()
    before = _version(ship_id)

    saved = client.post(f"/api/erp/shipment/update/{ship_id}", json={"construction_time": "오후 1시"}).get_json()["data"]
    assert (saved["base_version"], saved["version"]) == (before, before + 1)
    assert _save_names(client, ship_id, ["김대수"], before).status_code == 409
    assert _save_names(client, ship_id, ["김대수"], saved["version"]).status_code == 200


def test_base_version_does_not_follow_linked_as(client) -> None:
    """묶인 AS 를 맞추며 판 번호가 더 올라도 ``base_version`` 은 이 저장 바로 앞의 번호다."""
    user = _login_cs_staff(client, "ship-base-version-linked")
    ship_id, _ = _make_ship_kst_today()
    _apply(client, ship_id, _make_as_order_with_cycle(user.id))
    before = _version(ship_id)

    saved = _save_names(client, ship_id, ["김대수"], before).get_json()["data"]
    assert saved["base_version"] == before
    assert saved["version"] == _version(ship_id) > before + 1
