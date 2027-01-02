"""협력사 단가표 · 명세서 양식 저장의 오류 길이 옛 코드와 새 코드에서 같은지 본다."""

from __future__ import annotations

import logging

import pytest
from sqlalchemy.exc import SQLAlchemyError

from db import db_session
from foms.api import partner_price_list as old_api
from foms.areas.partner_admin.routes import price_list as new_api
from models import SystemSetting
from tests.areas.partner_portal.routes_kit import boom, json_request, outside_for, status_of
from tests.security.partner_fixtures import world  # noqa: F401

SAVE_LIST = (old_api.api_save_price_list, new_api.api_save_price_list)
SAVE_PROFILE = (old_api.api_save_statement_profile, new_api.api_save_statement_profile)
_BODY = {"supplier": {"name": "홍길동가구", "phone": "010-0000-0000"}, "receiver": {"ceo": "김철수"}}
_SAVES = {
    "list": (SAVE_LIST, ("foms.services.partners.price_list:save_price_list",
                         "foms.areas.partner_admin.service.price_list:save_price_list"), "단가표 저장 실패"),
    "profile": (SAVE_PROFILE, ("foms.services.partners.statement_profile:save_profile",
                               "foms.areas.partner_admin.service.statement_profile:save_profile"),
                "명세서 양식 정보 저장 실패"),
}


@pytest.mark.parametrize("kind", sorted(_SAVES))
def test_save_db_error(app, world, caplog, kind):
    """(오류 길) 저장이 DB 에서 막히면 500 으로 답하고 오류 기록을 남긴다."""
    routes, names, message = _SAVES[kind]
    outside = outside_for(app)
    for name in names:
        outside.twin.swap(name, boom(SQLAlchemyError("down")))
    with caplog.at_level(logging.ERROR):
        seen, _events = outside.same(routes, world["org_a"], request=json_request({}), user_id=world["admin"])
    assert status_of(seen) == 500
    records = [r for r in caplog.records if message in r.getMessage()]
    assert len(records) == 2 and all(r.exc_info for r in records)
    assert (records[0].name, records[0].getMessage()) == (records[1].name, records[1].getMessage())


@pytest.mark.parametrize("version, stored, status", [
    ("abc", None, 409), ([1], None, 409), ("abc", 3, 409), (None, None, 200), ("", None, 200),
    (0, None, 200), ("3", 3, 200), (3.9, 3, 200), (2, 3, 409), (None, 3, 409),
])
def test_profile_version(app, world, version, stored, status):
    """화면이 보낸 판 번호가 숫자가 아니거나 비었을 때도 옛 코드와 같이 답한다."""
    if stored is not None:
        db_session.add(SystemSetting(setting_key="partner_statement_profile", version=stored,
                                     setting_value={"receivers": {"99": {"ceo": "이영희"}}, "extra": 1}))
        db_session.commit()
    outside = outside_for(app)
    seen, _events = outside.same(SAVE_PROFILE, world["org_a"], request=json_request({**_BODY, "version": version}),
                                 user_id=world["admin"])
    assert status_of(seen) == status


@pytest.mark.parametrize("value", [None, [], "글", {"receivers": []}, {"receivers": None, "supplier": "x"}])
def test_profile_odd_stored_value(app, world, value):
    """저장된 값의 모양이 어긋나 있어도 옛 코드와 같은 모양으로 덮어쓴다."""
    db_session.add(SystemSetting(setting_key="partner_statement_profile", setting_value=value, version=2))
    db_session.commit()
    outside = outside_for(app)
    seen, _events = outside.same(SAVE_PROFILE, world["org_a"], request=json_request({**_BODY, "version": 2}),
                                 user_id=world["admin"])
    assert status_of(seen) == 200


def test_first_save_race_is_refused_not_overwritten(app, world):
    """줄이 없다고 본 뒤 다른 쪽이 먼저 만들면 새 코드는 500 대신 409 로 거절한다(일부러 다르게 한 곳)."""
    outside = outside_for(app)
    for module in ("foms.services.partners.statement_profile", "foms.areas.partner_admin.service.statement_profile"):
        outside.twin.swap(f"{module}:load_profile", _load_then_other_writes(module))
    old, new = outside.twin.both(SAVE_PROFILE, world["org_a"], request=json_request({**_BODY, "version": 0}),
                                 user_id=world["admin"])
    assert (old.result.status_code, new.result.status_code) == (500, 409)
    assert "다른 사람이 양식 정보를 저장했습니다" in new.result.get_json()["error"]


def _load_then_other_writes(module: str):
    from importlib import import_module

    original = import_module(module).load_profile

    def loading(db):
        profile = original(db)
        db.execute(SystemSetting.__table__.insert().values(setting_key="partner_statement_profile",
                                                           setting_value={}, version=1))
        return profile

    return loading
