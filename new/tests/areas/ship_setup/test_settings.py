"""출고 설정 화면과 읽기 · 저장: 새 코드가 옛 코드와 똑같이 답하고 똑같이 적는다."""

from __future__ import annotations

import datetime
import json

import pytest

from db import db_session
from foms.api.shipment import settings as old_view
from foms.areas.ship_setup.routes import settings as new_view
from foms.areas.ship_setup.service import reference_save as new_save
from foms.services import shipment_reference as old_save
from foms.services.common import dashboard_cache
from foms.services.erp_shipment_settings import ERP_SHIPMENT_SETTINGS_KEY
from models import SecurityLog, SystemSetting, SystemSettingReceipt
from tests.areas.ship_setup.seeds import MANAGER, SAVED, SETTINGS, SHIPPER, VERSION, add_setting, add_settings, lists, save
from tests.areas.shipment.switch_pair import Call, Person


def _statuses(answers) -> list[int]:
    return [status for status, _text in answers]


def _stored() -> SystemSetting:
    return db_session.query(SystemSetting).filter_by(setting_key=ERP_SHIPMENT_SETTINGS_KEY).one()


@pytest.mark.parametrize("who", [
    SHIPPER, MANAGER, Person("가짜대표", role="ADMIN", team=None), Person("가짜영업", team="SALES"),
    Person("가짜보기", role="VIEWER"), None,
])
@pytest.mark.parametrize("path", ["/erp/shipment-settings", SETTINGS])
def test_읽기와_권한(pair, who, path) -> None:
    pair(add_settings, [Call(who, "GET", path)])


def test_화면은_조각으로도_통째로도_열린다(pair) -> None:
    page, piece = pair(add_settings, [
        Call(SHIPPER, "GET", "/erp/shipment-settings", headers={"X-Requested-With": ""}),
        Call(SHIPPER, "GET", "/erp/shipment-settings?fragment=1", headers={"X-FOMS-ERP-Shell-Tab": "1"}),
    ])
    assert page[0] == piece[0] == 200
    assert "가짜기사갑" in page[1]


def test_저장한_적이_없어도_읽힌다(pair) -> None:
    (_, text), (_, page) = pair(lambda: None, [Call(SHIPPER, "GET", SETTINGS),
                                             Call(SHIPPER, "GET", "/erp/shipment-settings")])
    assert page
    assert json.loads(text)["version"] == 1  # 읽기만 해도 기본값 줄이 생긴다.


@pytest.mark.parametrize("who", [
    SHIPPER, MANAGER, Person("가짜영업", team="SALES"), Person("가짜보기", role="VIEWER"),
    Person("가짜쉼", active=False), Person("가짜무소속", team=None), None,
])
def test_저장_권한(pair, who) -> None:
    pair(add_settings, [save(lists(), who=who)])


def test_저장하면_옛_칸은_지우고_보내지_않은_목록은_남긴다(pair) -> None:
    (status, text), = pair(add_settings, [save(lists(as_technicians=["가짜새수리"]))])
    assert status == 200
    assert json.loads(text)["data"]["version"] == VERSION + 1
    row = _stored()
    assert row.version == VERSION + 1
    assert row.setting_value["construction_workers"] == SAVED["construction_workers"]
    assert row.setting_value["as_technicians"] == ["가짜새수리"]
    assert row.setting_value["모르는 칸"] == {"그대로": True}
    assert not {"drawing_manager", "drawing_manager_en", "measurement_manager"} & set(row.setting_value)
    assert db_session.query(SystemSettingReceipt).count() == 1
    assert db_session.query(SecurityLog).count() == 1


def test_처음_저장(pair) -> None:
    answers = pair(lambda: None, [save(lists(), version=0), save(lists(), version=0), save(lists(), version=1)])
    assert _statuses(answers) == [200, 409, 200]
    assert _stored().version == 2


@pytest.mark.parametrize("value", [None, [], "글자"])
def test_저장된_값이_이상해도_새로_쓴다(pair, value) -> None:
    (status, _text), = pair(lambda: add_setting(ERP_SHIPMENT_SETTINGS_KEY, value), [save(lists(construction_workers=[]))])
    assert status == 200


@pytest.mark.parametrize(("header", "body", "status"), [
    ("3", {}, 200), ('"3"', {}, 200), (" 3 ", {}, 200), ("", {"settings_version": 3}, 200),
    ("", {"settings_version": " 3 "}, 200), ("3", {"settings_version": 9}, 200), ("9", {"settings_version": 3}, 409),
    ("2", {}, 409), ("셋".encode().decode("latin-1"), {}, 428), ("", {}, 428), ("", {"settings_version": None}, 428),
    ("", {"settings_version": "셋"}, 428), ("", {"settings_version": True}, 428), ("", {"settings_version": 0}, 409),
])
def test_판_번호(pair, header, body, status) -> None:
    (got, _text), = pair(add_settings, [Call(SHIPPER, "POST", SETTINGS, lists(**body), {"If-Match": header})])
    assert got == status


@pytest.mark.parametrize("body", [
    {"모름": 1}, lists(construction_time="글자"), lists(construction_time=["가", "가"]),
    lists(construction_workers=[{"name": "가짜협력"}]), lists(separate_installers=[{"name": "가짜기사갑", "kind": "partner"}]),
])
def test_못_받는_몸은_아무것도_바꾸지_않는다(pair, body) -> None:
    (status, text), = pair(add_settings, [save(body)])
    assert status in (400, 422)
    assert json.loads(text)["code"]
    assert _stored().version == VERSION


def test_몸이_없는_저장(pair) -> None:
    calls = [Call(SHIPPER, "POST", SETTINGS, headers={"If-Match": "3"}),
             Call(SHIPPER, "POST", SETTINGS, headers={"If-Match": "4"}, build=lambda: {"data": "{깨짐"})]
    assert _statuses(pair(add_settings, calls)) == [200, 200]


def test_같은_열쇠로_다시_보내면_한_번만_저장한다(pair) -> None:
    answers = pair(add_settings, [
        save(lists(), key="열쇠".encode().hex()), save(lists(), key="열쇠".encode().hex()),
        save(lists(site_extra=["다른 것"]), key="열쇠".encode().hex()),
        save(lists(), who=MANAGER, version=VERSION + 1, key="열쇠".encode().hex()),
        save(lists(), version=None, key="열쇠".encode().hex()), save(lists(), version=None, key="  "),
    ])
    assert _statuses(answers) == [200, 200, 409, 200, 200, 428]
    assert answers[0][1] == answers[1][1] == answers[4][1]
    assert _stored().version == VERSION + 2


@pytest.mark.parametrize(("late", "status"), [(-1, 409), (0, 200), (1, 200)])
def test_하루가_지난_열쇠는_받지_않는다(pair, late, status) -> None:
    from foms.areas.ship_setup.service.reference_rules import validate_reference_payload
    from foms.areas.ship_setup.service.reference_save import request_hash_for

    def seed() -> None:
        add_settings()
        now = datetime.datetime(2026, 12, 16, 5)
        db_session.add(SystemSettingReceipt(
            read_receipt_id="00000000-0000-0000-0000-000000000001", actor_user_id=1,
            setting_key=ERP_SHIPMENT_SETTINGS_KEY, policy_id="SHIPMENT_REFERENCE", idempotency_key="old",
            request_hash=request_hash_for(validate_reference_payload(lists())), response_status=200, response_body={},
            resulting_version=2, expires_at=now + datetime.timedelta(seconds=late)))
        db_session.commit()

    (got, _text), = pair(seed, [save(lists(), key="old")])
    assert got == status


def test_저장하다_탈이_나면_되돌리고_500(pair, monkeypatch) -> None:
    def broken(*_args, **_kwargs):
        raise RuntimeError("가짜 탈")

    for view in (old_view, new_view):
        monkeypatch.setattr(view, "update_shipment_reference_lists", broken)
    (status, text), = pair(add_settings, [save(lists())])
    assert status == 500
    assert "INTERNAL_ERROR" in text
    assert _stored().version == VERSION


def test_캐시를_못_비워도_저장은_남는다(pair, monkeypatch) -> None:
    def broken(*_families):
        raise RuntimeError("가짜 탈")

    monkeypatch.setattr(dashboard_cache, "invalidate_dashboard_families", broken)  # 옛 코드는 부를 때 불러온다.
    monkeypatch.setattr(new_view, "invalidate_dashboard_families", broken)
    (status, _text), = pair(add_settings, [save(lists())])
    assert status == 200
    assert _stored().version == VERSION + 1


@pytest.mark.parametrize(("hidden", "status"), [([2], 200), ([2, 3], 500)])
def test_같은_열쇠가_한발_먼저_저장됐으면_그쪽_답을_준다(pair, monkeypatch, hidden, status) -> None:
    """``hidden`` 번째 찾기에서는 먼저 저장된 영수증을 못 본 척한다. 끝내 못 찾으면 저장하지 않고 500 이다."""
    def forgetful(module) -> None:
        look, asked = module._lookup_receipt, []

        def lookup(*args):
            asked.append(args)
            return None if (len(asked) - 1) % 3 + 1 in hidden else look(*args)

        monkeypatch.setattr(module, "_lookup_receipt", lookup)

    for module in (old_save, new_save):
        forgetful(module)
    first, second = pair(add_settings, [
        save(lists(), key="twin"), save(lists(site_extra=["다른 것"]), version=VERSION + 1, key="twin"),
    ])
    assert (first[0], second[0]) == (200, status)
    assert (second[1] == first[1]) == (status == 200)
    assert (_stored().version, _stored().setting_value["site_extra"]) == (VERSION + 1, [])


def test_열쇠의_빈칸은_떼고_숫자로_온_이름도_옛것과_같이_다룬다(pair) -> None:
    answers = pair(add_settings, [
        save(lists(), key=" same "), save(lists(), key="same"),
        save(lists(site_extra=[12], measurement_managers=[{"name": 7, "phone": 8}]), version=VERSION + 1),
    ])
    assert answers[0] == answers[1]
